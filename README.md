# Euro Volunteer Finder

A **zero-dependency** local web dashboard that searches live official European portals for **fully funded, lesser-known (hidden gem)** volunteering and youth opportunities tailored to an **EU/EEA resident aged 21–22**.

## Data Sources (Live)
1. **Direct ESC Host Organisations** (`youth.europa.eu/volunteering/organisations_en`) — Accredited European Solidarity Corps hosts in lower-competition countries (Estonia, Latvia, Lithuania, Slovakia, Slovenia, Bulgaria, Romania, Croatia, Finland, and more). Great for direct cold-applying before opportunities hit famous social media pages.
2. **SALTO-YOUTH Open Calls** (`salto-youth.net/tools/european-training-calendar/`) — Upcoming fully funded Erasmus+ youth activities with exact deadlines and eligible country lists.
3. **SALTO-YOUTH Otlas Grassroots Projects** (`salto-youth.net/tools/otlas-partner-finding/`) — Lesser-known grassroots calls looking for partners & participants.

## Features
- **Hidden Gem Score (0–100):** Ranks opportunities higher when they are in smaller/secondary towns, lower-competition countries, grassroots/direct-apply sources, rural settings, and eligible for EU/EEA (age 21–22).
- **Live Sync:** Click **Sync Live Now** anytime to fetch fresh listings and store them in SQLite (`data/opportunities.db`).
- **Favorites, Application Tracker & Notes:** Bookmark opportunities, track status (`Not applied` / `Interested` / `Applied` / `Accepted`), and keep personal notes.
- **CSV Export:** Download your currently filtered results as a spreadsheet.

## Run It
```bash
cd "/home/kira/Documents/ai proojects/euro-volunteer-finder"
python3 app.py
```
Then open **http://127.0.0.1:8765** in your browser.
