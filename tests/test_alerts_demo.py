import time

import httpx
import respx

from gigsonar.alerts.telegram import TelegramAlerter
from gigsonar.alerts.discord import DiscordAlerter
from gigsonar.db import DB
from gigsonar.demo.seed import seed_demo
from gigsonar.models import Lead
from gigsonar.sources.rss import RSSSource


def _lead(lid=1):
    return Lead(id=lid, source="freelancer", external_id="e1", title="Need a telegram bot",
                body="b", url="https://example.com/1", author="a", created_at=time.time(),
                budget_min=100, budget_max=300, currency="USD", feed_name="",
                score=88, explanation=[], matched_keywords=["telegram bot"])


@respx.mock
async def test_telegram_send_posts_message():
    route = respx.post(url__startswith="https://api.telegram.org/bot123:tok/sendMessage").mock(
        return_value=httpx.Response(200, json={"ok": True}))
    a = TelegramAlerter("123:tok", "555")
    await a.send(_lead())
    body = route.calls[0].request.content.decode()
    assert "555" in body and "Hot lead" in body and "contacted:1" in body


@respx.mock
async def test_telegram_api_error_raises():
    respx.post(url__startswith="https://api.telegram.org/bot123:tok/sendMessage").mock(
        return_value=httpx.Response(200, json={"ok": False, "description": "chat not found"}))
    try:
        await TelegramAlerter("123:tok", "555").send(_lead())
        assert False
    except RuntimeError:
        pass


@respx.mock
async def test_discord_send():
    route = respx.post("https://discord.com/api/webhooks/x/y").mock(
        return_value=httpx.Response(204))
    await DiscordAlerter("https://discord.com/api/webhooks/x/y").send(_lead())
    assert route.called


def test_telegram_chat_id_fallback_to_db():
    db = DB(":memory:")
    a = TelegramAlerter("123:tok", "", db=db)
    assert not a.configured
    db.set_setting("telegram_chat_id", "777")
    assert a.configured and a.resolved_chat_id == "777"


def test_demo_seed_scores_and_labels():
    db = DB(":memory:")
    added = seed_demo(db)
    leads = db.list_leads(limit=100)
    assert added == 40 and len(leads) == 40
    assert all(l.is_sample for l in leads)
    assert max(l.score for l in leads) >= 75          # radar finds hot samples
    assert min(l.score for l in leads) < 40           # and filters junk
    assert seed_demo(db) == 0                          # idempotent


def test_rss_parses_feed(monkeypatch):
    class E(dict):
        published_parsed = time.localtime()
        id = "job-1"  # feedparser exposes entry ids as attributes too

    e = E(title="Python automation contract", link="https://jobs.example.com/1",
          summary="We need someone to automate reports")

    class Parsed:
        bozo = False
        entries = [e]

    import feedparser
    monkeypatch.setattr(feedparser, "parse", lambda *a, **k: Parsed())
    import asyncio
    posts = asyncio.run(RSSSource(feeds=[("TestFeed", "https://x")]).fetch())
    assert len(posts) == 1
    assert posts[0].feed_name == "TestFeed" and posts[0].external_id == "job-1"
