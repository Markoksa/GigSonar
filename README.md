<div align="center">

<img src="docs/img/banner.png" alt="GigSonar: find the gig before everyone else" width="100%">

# GigSonar

**A self-hosted freelance lead radar.** It watches job sources for posts asking for the skills you sell, scores every post 0 to 100 with a full explanation, and pings you on Telegram when one is hot.

[![CI](https://github.com/Markoksa/gigsonar/actions/workflows/ci.yml/badge.svg)](https://github.com/Markoksa/gigsonar/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-82b6b9.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-35737a.svg)](pyproject.toml)
[![Tests](https://img.shields.io/badge/tests-36%20passing-7bc4a0.svg)](tests)
[![Local-first](https://img.shields.io/badge/data-local%20SQLite-82b6b9.svg)](#why-gigsonar)
[![No auto-outreach](https://img.shields.io/badge/auto--outreach-never-e08f8f.svg)](#what-it-will-never-do)

</div>

<p align="center"><img src="docs/img/tour.gif" alt="GigSonar tour: radar, lead breakdown, pipeline, analytics, keywords" width="860"></p>

> It finds the work. You do the talking. GigSonar never contacts anyone for you.

## Why GigSonar

Freelance sources are noisy. The good posts ("need a telegram bot, budget $400, urgent") sit between tutorials, full-time jobs and spam. GigSonar filters that noise with a score you can read, not a black box, so you spend your time on the few posts worth answering.

- **Fast.** It sweeps your sources on a timer and shows new posts live, hottest first.
- **Explainable.** Open any lead to see exactly why it got its score, point by point.
- **Private.** One SQLite file on your machine. No account, no cloud, no tracking.
- **Calm.** Telegram alerts have a rate cap and quiet hours, so your phone stays usable.

## Screenshots

Built phone-first. The same layout scales up: a bottom tab bar on a phone, an icon rail and a list-plus-detail split on a tablet or desktop.

<p align="center"><img src="docs/img/mobile-overview.png" alt="GigSonar on a phone: radar, lead breakdown, pipeline, and the light theme" width="900"></p>

| Dark | Light |
|---|---|
| ![Radar with the selected lead and its score breakdown, dark](docs/img/radar-dark.png) | ![Radar with the selected lead and its score breakdown, light](docs/img/radar-light.png) |
| ![Pipeline, dark](docs/img/pipeline-dark.png) | ![Pipeline, light](docs/img/pipeline-light.png) |
| ![Analytics, dark](docs/img/analytics-dark.png) | ![Analytics, light](docs/img/analytics-light.png) |

<details>
<summary>More screens: keywords, sources, settings, first-run welcome, every mobile page</summary>

| Dark | Light |
|---|---|
| ![Keywords, dark](docs/img/keywords-dark.png) | ![Keywords, light](docs/img/keywords-light.png) |
| ![Sources, dark](docs/img/sources-dark.png) | ![Sources, light](docs/img/sources-light.png) |
| ![Settings, dark](docs/img/settings-dark.png) | ![Settings, light](docs/img/settings-light.png) |

![First-run welcome](docs/img/onboarding-dark.png)

<p>
<img src="docs/img/mobile-radar-dark.png" width="170"> <img src="docs/img/mobile-detail-dark.png" width="170"> <img src="docs/img/mobile-pipeline-dark.png" width="170"> <img src="docs/img/mobile-analytics-dark.png" width="170"><br>
<img src="docs/img/mobile-keywords-light.png" width="170"> <img src="docs/img/mobile-sources-light.png" width="170"> <img src="docs/img/mobile-settings-light.png" width="170"> <img src="docs/img/mobile-onboarding-dark.png" width="170">
</p>

A short screen tour is also in [docs/img/tour.mp4](docs/img/tour.mp4). Screenshots show the 40 labeled sample leads (marked SAMPLE in the app), never real client data.
</details>

## Features

- **Live radar.** New leads stream in over server-sent events. Search, keyword chips, and tabs for All, Hot, New, Contacted and Skipped.
- **Explainable scoring.** Keyword match (up to 40), budget (20), freshness (15), source quality (10), hiring wording (8), urgency (7), minus penalties for tutorials, homework and "exposure" posts.
- **Telegram alerts.** Hot leads arrive with Open post, Contacted and Skip buttons. Tapping a button updates your pipeline in the app.
- **Pipeline board.** Drag leads through New, Contacted, Negotiating, Won or Skipped.
- **Sources.** Freelancer.com (official public API), Hacker News (Algolia API) and any RSS or Atom job feed. Reddit is an optional adapter, off by default.
- **Analytics.** Client posts per day, average score, best keywords, where leads come from.
- **Dark and light themes**, a phone-first layout (bottom tab bar, list then detail with Back), and keyboard shortcuts (`/` to search, `j` and `k` to move through leads, `Esc` to go back).
- **Demo mode.** 40 labeled sample leads so you can explore before the first real sweep.

## Quick start

```bash
git clone https://github.com/Markoksa/gigsonar.git
cd gigsonar
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -e .
cp .env.example .env
gigsonar --demo        # loads 40 sample leads, then serves
# open http://127.0.0.1:8000
```

With Docker:

```bash
cp .env.example .env
docker compose up -d --build
```

Run one sweep from the command line and print a per-source report:

```bash
gigsonar --once
```

### Telegram alerts (2 minutes)

1. In Telegram, message **@BotFather**, send `/newbot`, pick a name.
2. Put the token in `.env` as `GIGSONAR_TELEGRAM_BOT_TOKEN`, then restart GigSonar.
3. Send **one message, anything, to your new bot.** GigSonar finds your chat ID by itself.

Leads at or above your hot score (default 70) now arrive on your phone. Tune the hot score, the hourly cap and quiet hours in Settings. Never commit `.env`; it is already in `.gitignore`.

## How scoring works

| Signal | Points |
|---|---|
| Keyword match (your list) | up to 40 |
| Budget (stated) | up to 20 |
| Freshness (fades over 72 hours) | up to 15 |
| Source quality | up to 10 |
| Wording that shows they want to hire | up to 8 |
| Urgency wording | up to 7 |
| Penalties (tutorial, homework, "for fun", unpaid) | down to -30 |

The default hot score of 70 was set from real data: in the first live sweep, 75 would have alerted on none of 262 real leads, while 70 caught the best match. Change it any time in Settings.

## Architecture

```mermaid
flowchart LR
  subgraph Sources
    F[Freelancer.com API]
    H[Hacker News API]
    R[RSS / Atom feeds]
  end
  S[Scheduler<br/>APScheduler] --> P[Pipeline]
  F --> P
  H --> P
  R --> P
  P --> K[Scoring<br/>keywords, budget, freshness]
  K --> D[(SQLite)]
  D --> W[FastAPI + htmx dashboard]
  D --> A[Alerts<br/>Telegram, Discord]
  A -->|button taps| D
```

```text
src/gigsonar/
  sources/   one adapter per source (freelancer, hackernews, rss, reddit)
  scoring/   explainable scoring engine
  alerts/    Telegram and Discord, rate cap, quiet hours
  web/       FastAPI app, Jinja templates, htmx, SortableJS (vendored, no build step)
  demo/      40 labeled sample leads
tests/       36 tests
```

## Honest limits

- **It is a filter, not a crystal ball.** The score is a transparent heuristic. Expect some good leads at 60 and some weak ones at 75. Tune your keywords.
- **Public sources only.** Freelancer.com and Hacker News are searched through their public APIs. Hacker News has fewer real gigs than Freelancer.com.
- **Single user, local.** There is no login. Run it on your own machine or behind your own auth. Do not expose it to the internet as is.
- **One Telegram chat.** Alerts go to the first chat that messages your bot.
- **Budgets are parsed from text** and are sometimes missing or in another currency. The app shows "budget not stated" instead of guessing.
- **Tested on Linux with Python 3.10 (by hand) and 3.12 (CI).** macOS and Windows should work but are not tested yet.

### What it will never do

- Contact clients or send proposals for you.
- Automate or scrape Upwork or LinkedIn.
- Send your data anywhere. Alerts go only to the bot you configure.

Reddit: the adapter is included but **off by default**. Reddit's Data API terms need a separate agreement for lead-generation use. Read them and enable it only if your use qualifies.

## Roadmap

- [ ] Telegram channel ingestion
- [ ] Upwork email-alert ingestion (your own alerts, never scraping)
- [ ] Digest mode (one summary instead of instant alerts)
- [ ] macOS and Windows in CI
- [ ] Optional login for shared hosting

## Development

```bash
pip install -e ".[dev]"
pytest          # 36 tests
```

See [CONTRIBUTING.md](CONTRIBUTING.md). Security issues: [SECURITY.md](SECURITY.md).

## License

MIT. See [LICENSE](LICENSE).
