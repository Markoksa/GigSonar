import time

from gigsonar.config import Settings
from gigsonar.db import DB
from gigsonar.models import RawPost
from gigsonar.pipeline import Pipeline, normalize_url, seed_default_keywords


def test_normalize_url_keeps_identifying_params():
    assert normalize_url("https://news.ycombinator.com/item?id=123") == \
        "https://news.ycombinator.com/item?id=123"
    assert normalize_url("https://Site.com/x/?id=5&utm_source=mail#frag") == "https://site.com/x?id=5"


class FakeSource:
    name = "fake"

    def __init__(self, posts):
        self.posts = posts

    async def fetch(self):
        return self.posts


def _post(external_id, title="Need a telegram bot", age_min=2):
    return RawPost(source="fake", external_id=external_id, title=title,
                   body="hiring someone to build it, budget $400", url=f"https://example.com/{external_id}",
                   author="a", created_at=time.time() - age_min * 60,
                   budget_max=400, currency="USD")


async def test_run_source_dedupes_and_scores():
    db = DB(":memory:")
    seed_default_keywords(db)
    pipe = Pipeline(db, Settings())
    r = await pipe.run_source(FakeSource([_post("1"), _post("1"), _post("2")]))
    assert r["fetched"] == 3 and r["new"] == 2
    leads = db.list_leads()
    assert len(leads) == 2 and all(l.score > 0 for l in leads)


async def test_no_alerts_without_channels_but_leads_stored():
    db = DB(":memory:")
    seed_default_keywords(db)
    pipe = Pipeline(db, Settings(hot_threshold=10), alerters=[])
    await pipe.run_source(FakeSource([_post("1")]))
    assert db.alerts_last_hour() == 0
    assert len(db.list_leads()) == 1


async def test_alert_rate_cap():
    sent = []

    class FakeAlerter:
        channel = "fakechan"
        configured = True

        async def send(self, lead):
            sent.append(lead.id)

    db = DB(":memory:")
    seed_default_keywords(db)
    pipe = Pipeline(db, Settings(hot_threshold=10, max_alerts_per_hour=2), [FakeAlerter()])
    await pipe.run_source(FakeSource([_post(str(i)) for i in range(5)]))
    assert len(sent) == 2


def test_quiet_hours():
    s = Settings(quiet_hours_start=0, quiet_hours_end=23)
    pipe = Pipeline(DB(":memory:"), s)
    assert pipe.in_quiet_hours() is True
    pipe2 = Pipeline(DB(":memory:"), Settings())
    assert pipe2.in_quiet_hours() is False
