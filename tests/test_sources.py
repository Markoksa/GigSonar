import respx
import httpx
import time

from gigsonar.sources.freelancer import FreelancerSource
from gigsonar.sources.hackernews import HackerNewsSource


@respx.mock
async def test_freelancer_parses_projects():
    payload = {
        "status": "success",
        "result": {"projects": [{
            "id": 42, "title": "Telegram bot needed", "description": "build me a bot",
            "submitdate": time.time() - 300, "budget": {"minimum": 100, "maximum": 300,
            "currency": {"code": "USD"}}, "owner_id": 7}]}}
    respx.get("https://www.freelancer.com/api/projects/0.1/projects/active").mock(
        return_value=httpx.Response(200, json=payload))
    posts = await FreelancerSource(queries=["telegram bot"]).fetch()
    assert len(posts) == 1
    p = posts[0]
    assert p.source == "freelancer" and p.external_id == "42"
    assert p.budget_max == 300 and p.title == "Telegram bot needed"
    assert "freelancer.com" in p.url


@respx.mock
async def test_hackernews_parses_algolia():
    payload = {"hits": [{"objectID": "99", "title": "Ask HN: Who is hiring?",
                         "story_text": "looking for a scraper", "author": "x",
                         "created_at_i": time.time() - 600}]}
    respx.get(url__startswith="https://hn.algolia.com/api/v1/search").mock(
        return_value=httpx.Response(200, json=payload))
    posts = await HackerNewsSource(queries=["scraper"]).fetch()
    assert len(posts) == 1
    assert posts[0].external_id == "99"
    assert posts[0].url.endswith("id=99")


@respx.mock
async def test_freelancer_http_error_raises():
    respx.get("https://www.freelancer.com/api/projects/0.1/projects/active").mock(
        return_value=httpx.Response(500))
    try:
        await FreelancerSource(queries=["x"]).fetch()
        assert False, "should raise"
    except Exception:
        pass
