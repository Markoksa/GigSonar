"""The pipeline: fetch -> dedupe -> score -> store -> alert."""
from __future__ import annotations

import hashlib
import time
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from .config import Settings
from .db import DB
from .models import AlertLog, Lead, RawPost
from .scoring.engine import score_post
from .scoring.rules import DEFAULT_INCLUDE, DEFAULT_INTENT, DEFAULT_EXCLUDE


TRACKING_PARAMS = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
                   "ref", "fbclid", "gclid", "mc_cid", "mc_eid"}


def normalize_url(url: str) -> str:
    """Strip tracking params and fragments for URL-level dedupe. Keeps identifying
    query params (e.g. Hacker News `?id=...`)."""
    try:
        p = urlparse(url.strip().lower())
        kept = [(k, v) for k, v in parse_qsl(p.query) if k not in TRACKING_PARAMS]
        query = urlencode(kept)
        return urlunparse((p.scheme, p.netloc, p.path.rstrip("/"), "", query, ""))
    except Exception:
        return url


def url_hash(post: RawPost) -> str:
    return hashlib.sha256(normalize_url(post.url).encode()).hexdigest()[:32] if post.url else ""


def seed_default_keywords(db: DB) -> None:
    if db.list_keywords():
        return
    for phrase, w in DEFAULT_INCLUDE.items():
        db.upsert_keyword(phrase, w, "include")
    for phrase, w in DEFAULT_INTENT.items():
        db.upsert_keyword(phrase, w, "intent")
    for phrase, w in DEFAULT_EXCLUDE.items():
        db.upsert_keyword(phrase, w, "exclude")


class Pipeline:
    def __init__(self, db: DB, settings: Settings, alerters: list | None = None):
        self.db = db
        self.settings = settings
        self.alerters = alerters or []        # list of objects with .channel and .send(lead)
        self.on_new_lead = None               # optional async callback for SSE

    def build_lead(self, post: RawPost, keywords: list[dict], is_sample: bool = False) -> Lead:
        score, explanation, matched = score_post(post, keywords)
        return Lead(id=None, source=post.source, external_id=post.external_id, title=post.title,
                    body=post.body, url=post.url, author=post.author, created_at=post.created_at,
                    budget_min=post.budget_min, budget_max=post.budget_max, currency=post.currency,
                    feed_name=post.feed_name, score=score, explanation=explanation,
                    matched_keywords=matched, is_sample=is_sample)

    def in_quiet_hours(self) -> bool:
        s, e = self.settings.quiet_hours_start, self.settings.quiet_hours_end
        if s is None or e is None:
            return False
        hour = int(time.strftime("%H"))
        return (s <= hour < e) if s < e else (hour >= s or hour < e)

    async def run_source(self, source) -> dict:
        """Fetch one source, store new leads, alert on hot ones. Returns a sweep report."""
        keywords = self.db.list_keywords(enabled_only=True)
        report = {"source": source.name, "fetched": 0, "new": 0, "hot": 0, "ok": True, "error": ""}
        try:
            posts = await source.fetch()
            report["fetched"] = len(posts)
        except Exception as exc:
            report.update(ok=False, error=str(exc)[:300])
            self.db.touch_source(source.name, ok=False, error=report["error"])
            return report

        for post in posts:
            if not post.external_id or not post.title:
                continue
            lead = self.build_lead(post, keywords)
            lead_id = self.db.insert_lead(lead, url_hash=url_hash(post))
            if lead_id is None:
                continue  # duplicate
            lead.id = lead_id
            report["new"] += 1
            if self.on_new_lead:
                await self.on_new_lead(lead)
            if lead.score >= self.settings.hot_threshold and not self.in_quiet_hours():
                report["hot"] += 1
                await self._alert(lead)
        self.db.touch_source(source.name, ok=True, new_leads=report["new"])
        return report

    async def _alert(self, lead: Lead) -> None:
        if self.db.alerts_last_hour() >= self.settings.max_alerts_per_hour:
            return
        for alerter in self.alerters:
            if not alerter.configured:
                continue
            try:
                await alerter.send(lead)
                self.db.log_alert(AlertLog(
                    lead_id=lead.id, channel=alerter.channel))
            except Exception as exc:
                self.db.log_alert(AlertLog(
                    lead_id=lead.id, channel=alerter.channel, ok=False, error=str(exc)[:300]))
