"""Hidden-gem scoring and EU/EEA eligibility matching."""

from datetime import date, datetime
import re

# Major capitals & ultra-famous destinations that get flooded with applicants
FAMOUS_CITIES = {
    "paris", "berlin", "madrid", "barcelona", "rome", "milan", "amsterdam",
    "lisbon", "porto", "prague", "vienna", "munich", "hamburg", "brussels",
    "london", "stockholm", "copenhagen", "oslo", "dublin", "athens", "budapest",
    "warsaw", "zurich", "geneva", "florence", "venice", "valencia", "seville",
    "lyon", "marseille", "nice", "rotterdam", "antwerp", "cologne", "frankfurt",
}

# Countries with typically lower application volume for EU youth volunteering
LESS_FAMOUS_COUNTRIES = {
    "estonia", "latvia", "lithuania", "slovakia", "slovenia", "bulgaria",
    "romania", "croatia", "hungary", "poland", "czech republic", "czechia",
    "cyprus", "malta", "finland", "iceland", "serbia", "montenegro",
    "north macedonia", "bosnia and herzegovina", "albania", "moldova",
    "georgia", "armenia", "slovak republic", "luxembourg",
}

# EU / EEA + associated programme countries for a 21-22 year old EU/EEA resident
EU_EEA_COUNTRIES = {
    "austria", "belgium", "bulgaria", "croatia", "cyprus", "czech republic",
    "czechia", "denmark", "estonia", "finland", "france", "germany", "greece",
    "hungary", "ireland", "italy", "latvia", "lithuania", "luxembourg", "malta",
    "netherlands", "poland", "portugal", "romania", "slovakia", "slovak republic",
    "slovenia", "spain", "sweden", "iceland", "liechtenstein", "norway",
    "eu", "european union", "eea", "all programme countries", "all countries",
    "erasmus+", "erasmus+ youth", "programme countries", "any country",
}

CATEGORY_RULES = [
    ("Environment & Nature", ["climate", "eco", "green", "sustain", "nature", "farm", "permaculture", "garden", "forest", "environment", "animal", "outdoor", "biodiversity", "degrowth"]),
    ("Tech & Media", ["digital", "tech", "ict", "media", "video", "photo", "podcast", "coding", "ai ", "artificial intelligence", "cyber", "radio", "journalism", "communication"]),
    ("Culture & Arts", ["art", "music", "theatre", "theater", "culture", "cultural", "heritage", "dance", "film", "creative", "festival", "library", "museum"]),
    ("Sport & Wellbeing", ["sport", "mental health", "wellbeing", "well-being", "health", "outdoor", "hiking", "fitness", "mindfulness", "games", "play"]),
    ("Education & Skills", ["education", "learning", "school", "teacher", "mentor", "literacy", "workshop", "training", "facilitat", "leadership", "entrepreneur"]),
    ("Inclusion & Social", ["inclusion", "inclusive", "disability", "migrant", "refugee", "equality", "gender", "human rights", "diversity", "solidarity", "marginal", "community"]),
    ("Civic & Democracy", ["democracy", "civic", "participation", "policy", "advocacy", "peace", "dialogue", "active citizen", "municipality", "governance"]),
]


def detect_category(title: str, description: str) -> str:
    text = f" {title} {description} ".lower()
    best_cat = "Youth & Community"
    best_hits = 0
    for cat, keywords in CATEGORY_RULES:
        hits = sum(1 for kw in keywords if kw in text)
        if hits > best_hits:
            best_hits = hits
            best_cat = cat
    return best_cat


def parse_deadline_date(deadline_str: str):
    if not deadline_str:
        return None
    s = deadline_str.strip()
    for fmt in ("%d %B %Y", "%Y-%m-%d", "%d %b %Y", "%B %d, %Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    m = re.search(r"(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})", s)
    if m:
        try:
            return datetime.strptime(f"{m.group(1)} {m.group(2)} {m.group(3)}", "%d %B %Y").date()
        except ValueError:
            try:
                return datetime.strptime(f"{m.group(1)} {m.group(2)} {m.group(3)}", "%d %b %Y").date()
            except ValueError:
                pass
    return None


def check_eligibility(eligible_text: str, source: str) -> str:
    """Return 'eligible', 'check', or 'restricted' for an EU/EEA 21-22yo applicant."""
    if source == "esc_orgs":
        return "eligible"
    if not eligible_text:
        return "check"
    lower = eligible_text.lower()
    if any(p in lower for p in ["all programme", "erasmus+", "eu/eea", "open to all", "worldwide", "all countries"]):
        return "eligible"
    tokens = [t.strip() for t in re.split(r"[,;/]", lower) if t.strip()]
    if any(any(eu in tok for eu in EU_EEA_COUNTRIES) for tok in tokens):
        return "eligible"
    if tokens:
        return "restricted"
    return "check"


def compute_hidden_gem_score(item: dict) -> tuple[int, list[str]]:
    """
    Score 0..100 favoring less-famous, lower-competition, open, eligible,
    fully-funded European opportunities.
    """
    score = 42
    reasons = []

    city = (item.get("city") or "").strip().lower()
    country = (item.get("country") or "").strip().lower()
    source = item.get("source") or ""
    title = (item.get("title") or "").lower()
    desc = (item.get("description") or "").lower()
    eligibility = item.get("eligibility_status") or "check"

    # 1. Location obscurity (biggest signal for "not famous")
    if city and not any(fc in city for fc in FAMOUS_CITIES):
        score += 18
        reasons.append("Lesser-known town / secondary city")
    elif city and any(fc in city for fc in FAMOUS_CITIES):
        score -= 8
        reasons.append("Major city (higher competition)")

    if country in LESS_FAMOUS_COUNTRIES:
        score += 14
        reasons.append(f"Lower-competition host country ({item.get('country')})")

    # 2. Source obscurity / direct-apply bonus
    if source == "esc_orgs":
        score += 16
        reasons.append("Direct ESC host org (most people skip cold-applying)")
    elif source == "salto_otlas":
        score += 14
        reasons.append("Grassroots Otlas project (hidden partner call)")
    elif source == "salto_calendar":
        score += 8
        reasons.append("Official Erasmus+ / SALTO call")

    # 3. Niche / rural keywords
    if any(k in f"{title} {desc}" for k in ["rural", "village", "island", "farm", "local community", "small town", "region", "mountain", "eco-village"]):
        score += 8
        reasons.append("Rural / local grassroots setting")

    # 4. Eligibility fit for 21-22yo EU/EEA resident
    if eligibility == "eligible":
        score += 10
        reasons.append("Matches EU/EEA (age 21–22) profile")
    elif eligibility == "restricted":
        score -= 18
        reasons.append("Check country list — may not include yours")

    # 5. Deadline freshness
    dl = parse_deadline_date(item.get("deadline") or "")
    if dl:
        days_left = (dl - date.today()).days
        if days_left < 0:
            score -= 40
            reasons.append("Deadline passed")
        elif 0 <= days_left <= 14:
            score += 10
            reasons.append(f"Closing soon ({days_left}d left — fewer last-minute applicants)")
        elif 15 <= days_left <= 45:
            score += 6
            reasons.append(f"Open window ({days_left}d left)")

    # 6. Fully funded guarantee
    if item.get("fully_funded", 1):
        score += 4

    final = max(5, min(100, score))
    return final, reasons
