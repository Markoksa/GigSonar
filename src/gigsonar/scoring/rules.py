"""Scoring rules. Each rule is independent and testable; every point is explained."""
from __future__ import annotations

import re
import time

from ..models import RawPost

# ---- default keyword weights (seeded into the DB on first run, editable in the UI) ----
DEFAULT_INCLUDE = {
    "discord bot": 40, "telegram bot": 40, "chatbot": 35, "web scraper": 35, "scraper": 30,
    "scraping": 30, "crawler": 30, "automation": 25, "fastapi": 25, "python script": 25,
    "python developer": 20, "api integration": 20, "selenium": 20, "playwright": 20,
    "bot developer": 35, "trading bot": 35, "whatsapp bot": 35,
}
DEFAULT_INTENT = {
    "looking for": 4, "need a": 4, "need someone": 6, "hiring": 5, "paid": 5,
    "budget": 4, "for hire": 4, "freelance": 3, "contract": 3, "build me": 5, "i will pay": 7,
}
DEFAULT_EXCLUDE = {
    "tutorial": -15, "learn": -10, "for fun": -12, "homework": -20, "unpaid": -20,
    "free work": -20, "how do i": -8, "course": -10, "internship": -8,
}

BUDGET_RE = re.compile(r"(?:\$\s?(\d[\d,]*(?:\.\d+)?)|(\d[\d,]*(?:\.\d+)?)\s?(?:usd|dollars))", re.I)
URGENT_RE = re.compile(r"\b(asap|urgent|this week|two weeks|immediately|today|tonight)\b", re.I)

# Only these currencies are treated as roughly dollar-weighted for budget points.
USD_LIKE = {"USD", "CAD", "AUD", "NZD", ""}


def rule_keywords(post: RawPost, keywords: list[dict]) -> tuple[int, list[str], list[dict]]:
    """Up to +40: sum of matched include-keyword weights, capped. Returns (points, matched, explanation)."""
    text = (post.title + " " + post.body).lower()
    matched, expl, total = [], [], 0
    for kw in keywords:
        if kw["kind"] != "include":
            continue
        if kw["phrase"].lower() in text:
            matched.append(kw["phrase"])
            total += kw["weight"]
            expl.append({"rule": "keyword", "points": kw["weight"], "detail": f'matched "{kw["phrase"]}"'})
    return min(total, 40), matched, expl


def rule_intent(post: RawPost, keywords: list[dict]) -> tuple[int, list[dict]]:
    """Up to +8: hiring-intent phrases."""
    text = (post.title + " " + post.body).lower()
    total, expl = 0, []
    for kw in keywords:
        if kw["kind"] != "intent":
            continue
        if kw["phrase"].lower() in text:
            total += kw["weight"]
            expl.append({"rule": "intent", "points": kw["weight"], "detail": f'intent "{kw["phrase"]}"'})
    return min(total, 8), expl


def extract_budget(post: RawPost) -> float | None:
    """Budget in USD-like terms: explicit source budget first, then $ amounts in text."""
    if post.budget_max and (post.currency in USD_LIKE):
        return float(post.budget_max)
    m = BUDGET_RE.search(post.title + " " + post.body)
    if m:
        raw = m.group(1) or m.group(2)
        try:
            return float(raw.replace(",", ""))
        except ValueError:
            return None
    return None


def rule_budget(post: RawPost) -> tuple[int, list[dict]]:
    """Up to +20 for stated budgets."""
    b = extract_budget(post)
    if b is None:
        return 0, []
    pts = 6 if b < 100 else 10 if b < 300 else 14 if b < 1000 else 18 if b < 3000 else 20
    return pts, [{"rule": "budget", "points": pts, "detail": f"budget ~${b:,.0f}"}]


def rule_freshness(post: RawPost) -> tuple[int, list[dict]]:
    """Up to +15, full points in the first 10 minutes, decaying over 72h."""
    age_min = (time.time() - post.created_at) / 60
    if age_min <= 10:
        pts = 15
    elif age_min <= 60:
        pts = 12
    elif age_min <= 360:
        pts = 9
    elif age_min <= 1440:
        pts = 6
    elif age_min <= 4320:
        pts = 3
    else:
        pts = 0
    if pts == 0:
        return 0, []
    return pts, [{"rule": "freshness", "points": pts, "detail": f"posted {int(age_min)} min ago"}]


SOURCE_QUALITY = {"freelancer": 10, "reddit": 8, "hackernews": 5, "rss": 4, "demo": 5}


def rule_source_quality(post: RawPost) -> tuple[int, list[dict]]:
    pts = SOURCE_QUALITY.get(post.source, 3)
    return pts, [{"rule": "source", "points": pts, "detail": f"source {post.source} (+{pts})"}]


def rule_urgency(post: RawPost) -> tuple[int, list[dict]]:
    m = URGENT_RE.search(post.title + " " + post.body)
    if not m:
        return 0, []
    return 7, [{"rule": "urgency", "points": 7, "detail": f'urgency "{m.group(0)}"'}]


def rule_penalty(post: RawPost, keywords: list[dict]) -> tuple[int, list[dict]]:
    """Up to -30 for learning/free/homework signals."""
    text = (post.title + " " + post.body).lower()
    total, expl = 0, []
    for kw in keywords:
        if kw["kind"] != "exclude":
            continue
        if kw["phrase"].lower() in text:
            total += kw["weight"]
            expl.append({"rule": "penalty", "points": kw["weight"], "detail": f'penalty "{kw["phrase"]}"'})
    return max(total, -30), expl
