import asyncio
import time

import httpx
import respx

from gigsonar.alerts.telegram import TelegramUpdatePoller
from gigsonar.db import DB
from gigsonar.models import Lead


def _lead(lid=None):
    return Lead(id=lid, source="freelancer", external_id="e1", title="t", body="b",
                url="https://example.com/1", author="a", created_at=time.time(),
                budget_min=None, budget_max=None, currency="USD", feed_name="",
                score=80, explanation=[], matched_keywords=[])


@respx.mock
async def test_poller_discovers_chat_id_and_applies_button():
    db = DB(":memory:")
    lid = db.insert_lead(_lead())
    updates = {"ok": True, "result": [
        {"update_id": 1, "message": {"chat": {"id": 4242}, "text": "hi"}},
        {"update_id": 2, "callback_query": {"id": "cb1", "data": f"contacted:{lid}"}},
    ]}
    respx.get(url__startswith="https://api.telegram.org/botT/getUpdates").mock(
        side_effect=[httpx.Response(200, json=updates),
                     httpx.Response(200, json={"ok": True, "result": []})])
    respx.post(url__startswith="https://api.telegram.org/botT/answerCallbackQuery").mock(
        return_value=httpx.Response(200, json={"ok": True}))
    poller = TelegramUpdatePoller("T", db)
    poller.start()
    await asyncio.sleep(0.3)
    await poller.stop()
    assert db.get_setting("telegram_chat_id") == "4242"
    assert db.get_lead(lid).status == "contacted"


def test_sources_toggle_and_add_feed(client2):
    c, web = client2
    c.post("/onboarding/start", data={"keywords": "telegram bot", "excludes": ""})
    r = c.post("/api/sources/hackernews/toggle")
    assert r.json()["ok"] is True
    assert web.state.db.get_setting("src_hackernews") == "0"
    c.post("/sources/add", data={"url": "https://example.com/feed.xml", "name": "x"},
           follow_redirects=False)
    assert "example.com" in web.state.settings.rss_feeds


def test_theme_and_sweep_endpoint(client2):
    c, web = client2
    c.post("/onboarding/start", data={"keywords": "telegram bot", "excludes": ""})
    assert c.post("/api/theme", json={"theme": "light"}).json()["ok"] is True
    assert web.state.db.get_setting("theme") == "light"
    # sweep runs in background; the endpoint must accept and redirect
    assert c.post("/api/sweep", follow_redirects=False).status_code == 303


def test_analytics_with_data(client2):
    c, web = client2
    c.post("/onboarding/start", data={"keywords": "telegram bot", "excludes": ""})
    c.post("/demo/load", follow_redirects=False)
    html = c.get("/analytics").text
    assert "Client posts per day" in html and "Keywords that find the most leads" in html
    # demo leads are spread over several days, so the charts must show more than one day
    import re
    heights = [int(h) for h in re.findall(r'<b style="height:(\d+)%', html)]
    assert len([h for h in heights if h > 3]) >= 3
    assert "<polyline" in html and "points=\"\"" not in html


def test_blank_env_values_do_not_crash(monkeypatch):
    """Regression: `cp .env.example .env` leaves quiet hours blank and used to crash startup."""
    from gigsonar.config import Settings
    monkeypatch.setenv("GIGSONAR_QUIET_HOURS_START", "")
    monkeypatch.setenv("GIGSONAR_QUIET_HOURS_END", "")
    s = Settings(_env_file=None)
    assert s.quiet_hours_start is None and s.quiet_hours_end is None
