"""SQLite storage for volunteering opportunities and user tracking."""

from datetime import datetime
import os
import sqlite3

DB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
DB_PATH = os.path.join(DB_DIR, "opportunities.db")


def get_conn() -> sqlite3.Connection:
    os.makedirs(DB_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS opportunities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                url TEXT NOT NULL UNIQUE,
                source TEXT NOT NULL,
                source_label TEXT,
                organization TEXT,
                city TEXT,
                country TEXT,
                dates TEXT,
                deadline TEXT,
                deadline_iso TEXT,
                description TEXT,
                eligible_countries TEXT,
                eligibility_status TEXT,
                category TEXT,
                fully_funded INTEGER DEFAULT 1,
                funding_label TEXT,
                age_range TEXT,
                hidden_gem_score INTEGER DEFAULT 50,
                score_reasons TEXT,
                is_saved INTEGER DEFAULT 0,
                application_status TEXT DEFAULT 'none',
                notes TEXT DEFAULT '',
                first_seen TEXT,
                last_seen TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sync_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                synced_at TEXT NOT NULL,
                salto_calendar INTEGER DEFAULT 0,
                salto_otlas INTEGER DEFAULT 0,
                esc_orgs INTEGER DEFAULT 0,
                total_unique INTEGER DEFAULT 0,
                new_added INTEGER DEFAULT 0
            )
            """
        )


def upsert_opportunities(items: list[dict], summary: dict) -> dict:
    now = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
    new_added = 0
    updated = 0

    with get_conn() as conn:
        for item in items:
            existing = conn.execute(
                "SELECT id FROM opportunities WHERE url = ?", (item["url"],)
            ).fetchone()
            if existing:
                conn.execute(
                    """
                    UPDATE opportunities SET
                        title = ?, source = ?, source_label = ?, organization = ?,
                        city = ?, country = ?, dates = ?, deadline = ?, deadline_iso = ?,
                        description = ?, eligible_countries = ?, eligibility_status = ?,
                        category = ?, fully_funded = ?, funding_label = ?, age_range = ?,
                        hidden_gem_score = ?, score_reasons = ?, last_seen = ?
                    WHERE url = ?
                    """,
                    (
                        item["title"], item["source"], item["source_label"], item["organization"],
                        item["city"], item["country"], item["dates"], item["deadline"], item["deadline_iso"],
                        item["description"], item["eligible_countries"], item["eligibility_status"],
                        item["category"], item["fully_funded"], item["funding_label"], item["age_range"],
                        item["hidden_gem_score"], item["score_reasons"], now, item["url"],
                    ),
                )
                updated += 1
            else:
                conn.execute(
                    """
                    INSERT INTO opportunities (
                        title, url, source, source_label, organization,
                        city, country, dates, deadline, deadline_iso,
                        description, eligible_countries, eligibility_status,
                        category, fully_funded, funding_label, age_range,
                        hidden_gem_score, score_reasons, first_seen, last_seen
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        item["title"], item["url"], item["source"], item["source_label"], item["organization"],
                        item["city"], item["country"], item["dates"], item["deadline"], item["deadline_iso"],
                        item["description"], item["eligible_countries"], item["eligibility_status"],
                        item["category"], item["fully_funded"], item["funding_label"], item["age_range"],
                        item["hidden_gem_score"], item["score_reasons"], now, now,
                    ),
                )
                new_added += 1

        conn.execute(
            """
            INSERT INTO sync_log (synced_at, salto_calendar, salto_otlas, esc_orgs, total_unique, new_added)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                now,
                summary.get("salto_calendar", 0),
                summary.get("salto_otlas", 0),
                summary.get("esc_orgs", 0),
                summary.get("total_unique", 0),
                new_added,
            ),
        )

    return {"synced_at": now, "new_added": new_added, "updated": updated, **summary}


def query_opportunities(
    q: str = "",
    source: str = "",
    country: str = "",
    category: str = "",
    eligibility: str = "",
    min_score: int = 0,
    saved_only: bool = False,
    sort: str = "hidden_gem",
) -> list[dict]:
    clauses = ["hidden_gem_score >= ?"]
    params: list = [min_score]

    if q:
        like = f"%{q.strip()}%"
        clauses.append("(title LIKE ? OR description LIKE ? OR city LIKE ? OR country LIKE ? OR organization LIKE ?)")
        params.extend([like, like, like, like, like])
    if source and source != "all":
        clauses.append("source = ?")
        params.append(source)
    if country and country != "all":
        clauses.append("country = ?")
        params.append(country)
    if category and category != "all":
        clauses.append("category = ?")
        params.append(category)
    if eligibility and eligibility != "all":
        clauses.append("eligibility_status = ?")
        params.append(eligibility)
    if saved_only:
        clauses.append("is_saved = 1")

    order_map = {
        "hidden_gem": "hidden_gem_score DESC, CASE WHEN deadline_iso = '' THEN 1 ELSE 0 END, deadline_iso ASC",
        "deadline": "CASE WHEN deadline_iso = '' THEN 1 ELSE 0 END, deadline_iso ASC, hidden_gem_score DESC",
        "newest": "first_seen DESC, hidden_gem_score DESC",
        "country": "country ASC, hidden_gem_score DESC",
    }
    order_sql = order_map.get(sort, order_map["hidden_gem"])

    sql = f"SELECT * FROM opportunities WHERE {' AND '.join(clauses)} ORDER BY {order_sql}"
    with get_conn() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [dict(r) for r in rows]


def update_opportunity(opp_id: int, updates: dict) -> dict | None:
    allowed = {"is_saved", "application_status", "notes"}
    fields = {k: v for k, v in updates.items() if k in allowed}
    if not fields:
        return None
    if "is_saved" in fields:
        fields["is_saved"] = 1 if fields["is_saved"] else 0
    if "application_status" in fields and fields["application_status"] not in {"none", "interested", "applied", "accepted"}:
        fields["application_status"] = "none"

    set_sql = ", ".join(f"{k} = ?" for k in fields)
    values = list(fields.values()) + [opp_id]
    with get_conn() as conn:
        conn.execute(f"UPDATE opportunities SET {set_sql} WHERE id = ?", values)
        row = conn.execute("SELECT * FROM opportunities WHERE id = ?", (opp_id,)).fetchone()
    return dict(row) if row else None


def get_stats() -> dict:
    with get_conn() as conn:
        total = conn.execute("SELECT COUNT(*) FROM opportunities").fetchone()[0]
        hidden_gems = conn.execute("SELECT COUNT(*) FROM opportunities WHERE hidden_gem_score >= 70").fetchone()[0]
        eligible = conn.execute("SELECT COUNT(*) FROM opportunities WHERE eligibility_status = 'eligible'").fetchone()[0]
        saved = conn.execute("SELECT COUNT(*) FROM opportunities WHERE is_saved = 1").fetchone()[0]
        applied = conn.execute("SELECT COUNT(*) FROM opportunities WHERE application_status = 'applied'").fetchone()[0]
        countries = [
            r[0]
            for r in conn.execute(
                "SELECT DISTINCT country FROM opportunities WHERE country != '' ORDER BY country ASC"
            ).fetchall()
        ]
        categories = [
            r[0]
            for r in conn.execute(
                "SELECT DISTINCT category FROM opportunities WHERE category != '' ORDER BY category ASC"
            ).fetchall()
        ]
        last_sync_row = conn.execute("SELECT * FROM sync_log ORDER BY id DESC LIMIT 1").fetchone()
    return {
        "total": total,
        "hidden_gems": hidden_gems,
        "eligible": eligible,
        "saved": saved,
        "applied": applied,
        "countries": countries,
        "categories": categories,
        "last_sync": dict(last_sync_row) if last_sync_row else None,
    }
