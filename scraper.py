"""Live multi-source scraper using Python stdlib only."""

from datetime import date
import html
import re
import urllib.error
import urllib.request

from scoring import (
    check_eligibility,
    compute_hidden_gem_score,
    detect_category,
    parse_deadline_date,
)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}


def _fetch(url: str, timeout: int = 18) -> str:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def _clean_text(raw: str) -> str:
    if not raw:
        return ""
    text = re.sub(r"<[^>]+>", " ", raw)
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _split_city_country(location: str) -> tuple[str, str]:
    loc = location.strip()
    if not loc:
        return "", ""
    if "," in loc:
        parts = [p.strip() for p in loc.rsplit(",", 1)]
        return parts[0], parts[1]
    return "", loc


def fetch_salto_calendar(pages: int = 3, per_page: int = 25) -> list[dict]:
    """Fetch upcoming fully-funded Erasmus+ / SALTO-YOUTH calls."""
    today = date.today()
    items = []
    for page in range(pages):
        offset = page * per_page
        url = (
            "https://www.salto-youth.net/tools/european-training-calendar/browse/"
            f"?b_offset={offset}&b_limit={per_page}&b_order=applicationDeadline"
            f"&b_application_deadline_after_day={today.day}"
            f"&b_application_deadline_after_month={today.month}"
            f"&b_application_deadline_after_year={today.year}"
        )
        try:
            body = _fetch(url)
        except Exception as exc:
            print(f"[SALTO Calendar] page {page + 1} failed: {exc}")
            break

        chunks = body.split('class="tool-item-description')
        if len(chunks) <= 1:
            break

        for chunk in chunks[1:]:
            link_m = re.search(
                r'<h2[^>]*>.*?<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>',
                chunk,
                re.S,
            )
            if not link_m:
                continue
            item_url = html.unescape(link_m.group(1)).strip()
            if item_url.startswith("/"):
                item_url = "https://www.salto-youth.net" + item_url
            title = _clean_text(link_m.group(2))

            dates_m = re.search(r'<p class="h5">(.*?)</p>', chunk, re.S)
            dates = _clean_text(dates_m.group(1)) if dates_m else ""

            loc_m = re.search(r'<p class="microcopy mrgn-btm-17">(.*?)</p>', chunk, re.S)
            location = _clean_text(loc_m.group(1)) if loc_m else ""
            city, country = _split_city_country(location)

            desc_m = re.search(r'<p class="mrgn-btm-22 h5">(.*?)</p>', chunk, re.S)
            description = _clean_text(desc_m.group(1)) if desc_m else ""

            dl_m = re.search(r'<p class="h3 mrgn-btm-2">(.*?)</p>', chunk, re.S)
            deadline = _clean_text(dl_m.group(1)) if dl_m else ""
            dl_obj = parse_deadline_date(deadline)
            deadline_iso = dl_obj.isoformat() if dl_obj else ""

            elig_m = re.search(r'<p class="tightened-bodycopy">(.*?)</p>', chunk, re.S)
            eligible_countries = _clean_text(elig_m.group(1)) if elig_m else "Check official page"

            record = {
                "title": title,
                "url": item_url,
                "source": "salto_calendar",
                "source_label": "SALTO-YOUTH Open Call",
                "organization": "Erasmus+ Youth Network",
                "city": city,
                "country": country,
                "dates": dates,
                "deadline": deadline,
                "deadline_iso": deadline_iso,
                "description": description[:600],
                "eligible_countries": eligible_countries,
                "eligibility_status": check_eligibility(eligible_countries, "salto_calendar"),
                "category": detect_category(title, description),
                "fully_funded": 1,
                "funding_label": "Fully Funded (Erasmus+ Travel, Food, Stay)",
                "age_range": "18–30+ (youth)",
            }
            score, reasons = compute_hidden_gem_score(record)
            record["hidden_gem_score"] = score
            record["score_reasons"] = " | ".join(reasons)
            items.append(record)

    return items


def fetch_salto_otlas() -> list[dict]:
    """Fetch grassroots partner-finding projects from SALTO Otlas."""
    url = "https://www.salto-youth.net/tools/otlas-partner-finding/projects/"
    try:
        body = _fetch(url)
    except Exception as exc:
        print(f"[SALTO Otlas] failed: {exc}")
        return []

    items = []
    chunks = body.split('class="tool-item tool-item-compact')
    for chunk in chunks[1:]:
        link_m = re.search(
            r'<h2[^>]*>.*?<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>',
            chunk,
            re.S,
        )
        if not link_m:
            continue
        item_url = html.unescape(link_m.group(1)).strip()
        if item_url.startswith("/"):
            item_url = "https://www.salto-youth.net" + item_url
        title = _clean_text(link_m.group(2))

        desc_m = re.search(r'<div class="summary project-summary[^"]*">(.*?)</div>', chunk, re.S)
        description = _clean_text(desc_m.group(1)) if desc_m else ""

        dates_m = re.search(r'<div class="project-dates[^"]*">(.*?)</div>', chunk, re.S)
        dates_raw = _clean_text(dates_m.group(1)) if dates_m else ""
        dates = dates_raw.replace("This project takes place:", "").strip()

        # Extract country hint from title if present (e.g. "from Türkiye", "in Bulgaria")
        country = ""
        m_c = re.search(r"\b(?:from|in)\s+([A-Z][a-zA-Züöäßéèíóú]+(?:\s+[A-Z][a-zA-Z]+)?)", title)
        if m_c:
            candidate = m_c.group(1).strip()
            if candidate not in {"Erasmus", "Europe", "European", "Youth", "Adult", "Digital", "Green"}:
                country = candidate

        record = {
            "title": title,
            "url": item_url,
            "source": "salto_otlas",
            "source_label": "Otlas Grassroots Call",
            "organization": "Grassroots Youth Organisation",
            "city": "",
            "country": country or "Europe",
            "dates": dates,
            "deadline": "Rolling / Check call",
            "deadline_iso": "",
            "description": description[:600],
            "eligible_countries": "EU / EEA & Erasmus+ Programme Countries",
            "eligibility_status": "eligible",
            "category": detect_category(title, description),
            "fully_funded": 1,
            "funding_label": "EU-Funded Project (Erasmus+ / ESC)",
            "age_range": "18–30",
        }
        score, reasons = compute_hidden_gem_score(record)
        record["hidden_gem_score"] = score
        record["score_reasons"] = " | ".join(reasons)
        items.append(record)

    return items


def fetch_esc_organisations(country_codes: list[str] | None = None) -> list[dict]:
    """
    Fetch real accredited European Solidarity Corps host organisations.
    Targeting lesser-known countries finds hidden low-competition hosts!
    """
    if country_codes is None:
        # Mix of lesser-known EU/EEA countries for genuine hidden gems
        country_codes = ["", "EE", "LV", "LT", "SK", "SI", "BG", "RO", "HR", "FI"]

    seen_urls = set()
    items = []
    for code in country_codes:
        url = f"https://youth.europa.eu/volunteering/organisations_en?town=&name=&pic=&country={code}&topic="
        try:
            body = _fetch(url, timeout=15)
        except Exception as exc:
            print(f"[ESC Orgs] country={code or 'ALL'} failed: {exc}")
            continue

        cards = body.split('<div class="card-content">')
        for card in cards[1:]:
            link_m = re.search(
                r'<a[^>]+href="(https://youth\.europa\.eu/volunteering/organisation/\d+_en)"[^>]*>(.*?)</a>',
                card,
                re.S,
            )
            if not link_m:
                continue
            org_url = link_m.group(1).strip()
            if org_url in seen_urls:
                continue
            seen_urls.add(org_url)
            org_name = _clean_text(link_m.group(2))

            loc_m = re.search(r'fa-location-arrow[^>]*></i>\s*(.*?)</p>', card, re.S)
            loc_raw = _clean_text(loc_m.group(1)) if loc_m else ""
            city, country = _split_city_country(loc_raw)
            if city:
                city = city.title()

            web_m = re.search(r'class="external-link[^"]*"[^>]*>(.*?)</a>', card, re.S)
            website = _clean_text(web_m.group(1)) if web_m else ""

            oid_m = re.search(r'<strong>OID:</strong>\s*([A-Z0-9]+)', card)
            oid = oid_m.group(1) if oid_m else ""

            desc = (
                f"Official EU-accredited European Solidarity Corps host organisation"
                f"{f' based in {city}, {country}' if city and country else ''}. "
                f"Direct-apply tip: email them with your CV and mention their ESC Quality Label"
                f"{f' (OID: {oid})' if oid else ''} to ask about upcoming fully funded volunteering spots."
            )
            if website:
                desc += f" Website: {website}"

            title = f"{org_name} — ESC Host Organisation"
            record = {
                "title": title,
                "url": org_url,
                "source": "esc_orgs",
                "source_label": "Direct ESC Host (Hidden)",
                "organization": org_name,
                "city": city,
                "country": country or "Europe",
                "dates": "Ongoing / Year-round",
                "deadline": "Rolling (Direct Inquiry)",
                "deadline_iso": "",
                "description": desc[:600],
                "eligible_countries": "All EU / EEA citizens aged 18–30",
                "eligibility_status": "eligible",
                "category": detect_category(org_name, desc),
                "fully_funded": 1,
                "funding_label": "Fully Funded (ESC: Travel, Housing, Food, Pocket Money, Insurance)",
                "age_range": "18–30",
            }
            score, reasons = compute_hidden_gem_score(record)
            record["hidden_gem_score"] = score
            record["score_reasons"] = " | ".join(reasons)
            items.append(record)

    return items


def fetch_all_sources() -> tuple[list[dict], dict]:
    """Fetch all live sources and return (deduplicated_items, source_counts)."""
    salto_cal = fetch_salto_calendar(pages=3, per_page=25)
    salto_otlas = fetch_salto_otlas()
    esc_orgs = fetch_esc_organisations()

    dedup = {}
    for item in salto_cal + salto_otlas + esc_orgs:
        key = item["url"].rstrip("/").lower()
        if key not in dedup:
            dedup[key] = item

    summary = {
        "salto_calendar": len(salto_cal),
        "salto_otlas": len(salto_otlas),
        "esc_orgs": len(esc_orgs),
        "total_unique": len(dedup),
    }
    return list(dedup.values()), summary
