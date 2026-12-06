# GigSonar v0.1.0

First public release.

**GigSonar is a self-hosted freelance lead radar.** It reads job sources, scores each post 0 to 100 with a readable breakdown, and alerts you on Telegram when one is hot. It never contacts anyone for you.

## Highlights
- Live radar dashboard with search, keyword chips and tabs for All, Hot, New, Contacted and Skipped
- Explainable scoring: every lead shows its points
- Telegram alerts with Open, Contacted and Skip buttons that update your pipeline
- Drag-and-drop pipeline board
- Sources: Freelancer.com API, Hacker News, RSS/Atom feeds (Reddit optional, off by default)
- Analytics, dark and light themes, mobile layout
- Demo mode with 40 labeled sample leads

## Install
```bash
git clone https://github.com/Markoksa/gigsonar.git && cd gigsonar
python -m venv .venv && source .venv/bin/activate
pip install -e . && cp .env.example .env
gigsonar --demo
```

## Verified before release
- 36 automated tests passing
- Live test against Freelancer.com, Hacker News and RSS (349 real leads in the first sweep)
- Browser test of every screen in dark, light and mobile
- A real Telegram alert delivered and a button tap confirmed in the pipeline

## Known limits
Single user with no login (run locally), one Telegram chat, heuristic scoring, Linux with Python 3.10 and 3.12 tested. See the README for the full list and roadmap.
