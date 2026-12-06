"""Total score 0-100 with a stored explanation for every point."""
from __future__ import annotations

from ..models import RawPost
from . import rules


def score_post(post: RawPost, keywords: list[dict]) -> tuple[int, list[dict], list[str]]:
    kw_pts, matched, kw_expl = rules.rule_keywords(post, keywords)
    intent_pts, intent_expl = rules.rule_intent(post, keywords)
    budget_pts, budget_expl = rules.rule_budget(post)
    fresh_pts, fresh_expl = rules.rule_freshness(post)
    source_pts, source_expl = rules.rule_source_quality(post)
    urgent_pts, urgent_expl = rules.rule_urgency(post)
    penalty_pts, penalty_expl = rules.rule_penalty(post, keywords)

    total = kw_pts + intent_pts + budget_pts + fresh_pts + source_pts + urgent_pts + penalty_pts
    total = max(0, min(100, total))
    explanation = kw_expl + intent_expl + budget_expl + fresh_expl + source_expl + urgent_expl + penalty_expl
    return total, explanation, matched
