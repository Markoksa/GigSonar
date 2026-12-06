"""Command line: `gigsonar` serves the dashboard; flags for one-shot sweeps and demo data."""
from __future__ import annotations

import argparse
import asyncio
import sys


def main() -> int:
    p = argparse.ArgumentParser(prog="gigsonar", description="Freelance lead radar.")
    p.add_argument("--demo", action="store_true", help="load 40 labeled sample leads, then serve")
    p.add_argument("--once", action="store_true", help="run one sweep and exit (prints a report)")
    p.add_argument("--host", default=None)
    p.add_argument("--port", type=int, default=None)
    args = p.parse_args()

    if args.once:
        from .config import load_settings
        from .db import DB
        from .pipeline import Pipeline, seed_default_keywords
        from .web.main import build_sources, state

        state.settings = load_settings()
        state.db = DB(state.settings.db_path)
        from .alerts.telegram import TelegramAlerter
        from .alerts.discord import DiscordAlerter
        state.pipeline = Pipeline(state.db, state.settings,
                                  [TelegramAlerter(state.settings.telegram_bot_token, state.settings.telegram_chat_id),
                                   DiscordAlerter(state.settings.discord_webhook_url)])
        seed_default_keywords(state.db)

        async def run():
            reports = []
            for src in build_sources():
                reports.append(await state.pipeline.run_source(src))
            return reports

        reports = asyncio.run(run())
        for r in reports:
            status = "ok" if r["ok"] else f"ERROR: {r['error']}"
            print(f"{r['source']:<12} fetched={r['fetched']:<4} new={r['new']:<4} hot={r['hot']:<3} {status}")
        return 0 if all(r["ok"] for r in reports) else 1

    import uvicorn
    from .config import load_settings
    from .db import DB
    settings = load_settings()
    if args.demo:
        from .demo.seed import seed_demo
        db = DB(settings.db_path)
        added = seed_demo(db)
        db.close()
        print(f"Loaded {added} sample leads (labeled SAMPLE).")
    uvicorn.run("gigsonar.web.main:app", host=args.host or settings.host,
                port=args.port or settings.port, reload=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
