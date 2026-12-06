import time

from gigsonar.db import DB
from gigsonar.models import AlertLog, Lead


def _lead(external_id="e1", url="https://example.com/a"):
    return Lead(id=None, source="freelancer", external_id=external_id, title="t", body="b",
                url=url, author="a", created_at=time.time(), budget_min=None, budget_max=None, currency='USD', feed_name='', score=80, explanation=[],
                matched_keywords=["telegram bot"], status="new", is_sample=False,
                first_seen=time.time())


def test_dedupe_on_source_and_external_id():
    db = DB(":memory:")
    assert db.insert_lead(_lead()) is not None
    assert db.insert_lead(_lead()) is None


def test_dedupe_on_url_hash():
    db = DB(":memory:")
    assert db.insert_lead(_lead("e1", "https://example.com/a"), url_hash="h1") is not None
    assert db.insert_lead(_lead("e2", "https://example.com/a?utm_source=x"), url_hash="h1") is None


def test_status_flow_and_counts():
    db = DB(":memory:")
    lid = db.insert_lead(_lead())
    db.set_status(lid, "contacted")
    assert db.get_lead(lid).status == "contacted"
    assert db.count_by_status()["contacted"] == 1


def test_alert_log_unique_per_channel():
    db = DB(":memory:")
    lid = db.insert_lead(_lead())
    a = AlertLog(lead_id=lid, channel="telegram")
    assert db.log_alert(a) is True
    assert db.log_alert(a) is False  # no double-alerting the same lead on the same channel
    assert db.alerts_last_hour() == 1


def test_keyword_crud():
    db = DB(":memory:")
    db.upsert_keyword("telegram bot", 10, "include")
    db.upsert_keyword("crypto", 0, "exclude")
    kws = db.list_keywords()
    assert {k["phrase"] for k in kws} == {"telegram bot", "crypto"}
    kid = kws[0]["id"]
    db.delete_keyword(kid)
    assert len(db.list_keywords()) == 1
