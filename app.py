"""Euro Volunteer Finder — zero-dependency local web dashboard."""

import csv
import io
import json
import mimetypes
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from db import get_stats, init_db, query_opportunities, update_opportunity, upsert_opportunities
from scraper import fetch_all_sources

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
HOST = os.environ.get("HOST", "0.0.0.0" if os.environ.get("RENDER") or os.environ.get("PORT") else "127.0.0.1")
PORT = int(os.environ.get("PORT", "8765"))


def _query_params_to_filters(qs: dict) -> dict:
    def first(key, default=""):
        vals = qs.get(key)
        return vals[0] if vals else default

    try:
        min_score = int(first("min_score", "0"))
    except ValueError:
        min_score = 0

    return {
        "q": first("q", ""),
        "source": first("source", "all"),
        "country": first("country", "all"),
        "category": first("category", "all"),
        "eligibility": first("eligibility", "all"),
        "min_score": min_score,
        "saved_only": first("saved_only", "false").lower() in {"1", "true", "yes"},
        "sort": first("sort", "hidden_gem"),
    }


class AppHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        print(f"[{self.address_string()}] {format % args}")

    def _send_json(self, payload: dict | list, status: int = 200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_static(self, rel_path: str):
        safe_path = os.path.normpath(os.path.join(STATIC_DIR, rel_path.lstrip("/")))
        if not safe_path.startswith(STATIC_DIR) or not os.path.isfile(safe_path):
            self._send_json({"error": "Not found"}, 404)
            return
        mime, _ = mimetypes.guess_type(safe_path)
        with open(safe_path, "rb") as f:
            data = f.read()
        self.send_response(200)
        self.send_header("Content-Type", mime or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path == "/api/opportunities":
            filters = _query_params_to_filters(qs)
            items = query_opportunities(**filters)
            self._send_json({"items": items, "count": len(items)})
            return

        if path == "/api/stats":
            self._send_json(get_stats())
            return

        if path == "/api/export.csv":
            filters = _query_params_to_filters(qs)
            items = query_opportunities(**filters)
            buf = io.StringIO()
            cols = [
                "hidden_gem_score", "title", "source_label", "country", "city",
                "category", "dates", "deadline", "eligibility_status",
                "eligible_countries", "funding_label", "application_status",
                "is_saved", "notes", "url",
            ]
            writer = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore")
            writer.writeheader()
            for item in items:
                writer.writerow(item)
            data = buf.getvalue().encode("utf-8-sig")
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="euro-volunteering-hidden-gems.csv"')
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        if path == "/" or path == "/index.html":
            self._send_static("index.html")
            return

        self._send_static(path)

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/sync":
            try:
                items, summary = fetch_all_sources()
                result = upsert_opportunities(items, summary)
                self._send_json({"ok": True, "sync": result, "stats": get_stats()})
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, 500)
            return
        self._send_json({"error": "Not found"}, 404)

    def do_PATCH(self):
        parsed = urlparse(self.path)
        m = re.match(r"^/api/opportunities/(\d+)$", parsed.path)
        if not m:
            self._send_json({"error": "Not found"}, 404)
            return
        opp_id = int(m.group(1))
        length = int(self.headers.get("Content-Length", "0"))
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception:
            self._send_json({"error": "Invalid JSON"}, 400)
            return
        updated = update_opportunity(opp_id, body)
        if not updated:
            self._send_json({"error": "Opportunity not found or no valid fields"}, 404)
            return
        self._send_json({"ok": True, "item": updated, "stats": get_stats()})


def main():
    init_db()
    stats = get_stats()
    if stats["total"] == 0:
        print("Database is empty — running initial live sync from European portals...")
        try:
            items, summary = fetch_all_sources()
            res = upsert_opportunities(items, summary)
            print(f"Initial sync complete: {res['total_unique']} opportunities ({res['new_added']} new).")
        except Exception as exc:
            print(f"Warning: initial sync failed ({exc}). You can click 'Sync Live Now' in the dashboard.")

    server = ThreadingHTTPServer((HOST, PORT), AppHandler)
    print(f"\n🌍 Euro Volunteer Finder running at http://{HOST}:{PORT}\n")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down.")
        server.server_close()


if __name__ == "__main__":
    main()
