import time

from gigsonar.db import DB
from gigsonar.models import RawPost
from gigsonar.pipeline import seed_default_keywords
from gigsonar.scoring.engine import score_post


def _post(title, body, budget_max=None, age_min=5, source="freelancer"):
    return RawPost(source=source, external_id="x1", title=title, body=body,
                   url="https://example.com/1", author="a", created_at=time.time() - age_min * 60,
                   budget_max=budget_max, currency="USD")


def _kws():
    db = DB(":memory:")
    seed_default_keywords(db)
    return db.list_keywords(enabled_only=True)


def test_hot_lead_scores_high():
    score, expl, matched = score_post(
        _post("Need a telegram bot for my shop, urgent",
              "Looking to hire someone to build a telegram ordering bot this week. Budget $500.",
              budget_max=500), _kws())
    assert score >= 75
    assert "telegram bot" in matched
    assert any(e["rule"] == "budget" for e in expl)


def test_tutorial_post_scores_low():
    score, _, _ = score_post(
        _post("Show HN: A tutorial on building your first web scraper",
              "I wrote a beginner tutorial on web scraping, hope it helps someone learning!"), _kws())
    assert score < 50


def test_score_is_capped_at_100():
    score, _, _ = score_post(
        _post("Urgent: need a telegram bot, discord bot, web scraper and automation, hiring ASAP",
              "We are hiring a bot developer for telegram bot automation scraping work. "
              "Budget $9000. Need someone paid contract, urgent deadline this week.",
              budget_max=9000), _kws())
    assert 0 <= score <= 100


def test_freshness_decays():
    kws = _kws()
    fresh, _, _ = score_post(_post("Need a telegram bot", "hiring now", age_min=2), kws)
    stale, _, _ = score_post(_post("Need a telegram bot", "hiring now", age_min=60 * 72), kws)
    assert fresh > stale


def test_explanation_adds_up():
    score, expl, _ = score_post(_post("Need a telegram bot", "hiring now", budget_max=300), _kws())
    # final score is clamped/rounded; the explanation must account for it within rounding
    assert abs(sum(e["points"] for e in expl) - score) <= 1
