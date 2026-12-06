"""Any RSS/Atom feed. Default feeds are public job boards; add your own in Settings or .env."""
from __future__ import annotations

import time

import feedparser

from ..models import RawPost
from .base import Source

DEFAULT_FEEDS = [
    ("We Work Remotely - Programming", "https://weworkremotely.com/categories/remote-programming-jobs.rss"),
    ("Remotive", "https://remotive.com/remote-jobs/feed"),
    ("Himalayas", "https://himalayas.app/jobs/rss"),
    ("RemoteOK", "https://remoteok.com/remote-jobs.rss"),
]


class RSSSource(Source):
    name = "rss"

    def __init__(self, feeds: list[tuple[str, str]] | None = None):
        self.feeds = feeds or DEFAULT_FEEDS

    async def fetch(self) -> list[RawPost]:
        posts: list[RawPost] = []
        failures = []
        for feed_name, url in self.feeds:
            parsed = feedparser.parse(url, request_headers={"User-Agent": "gigsonar/1.0"})
            if parsed.bozo and not parsed.entries:
                failures.append(f"{feed_name}: {parsed.bozo_exception}")
                continue  # one bad feed must not sink the others
            for e in parsed.entries[:50]:
                ts = time.mktime(e.published_parsed) if getattr(e, "published_parsed", None) else time.time()
                posts.append(RawPost(
                    source=self.name,
                    external_id=getattr(e, "id", "") or e.get("link", ""),
                    title=(e.get("title") or "").strip(),
                    body=e.get("summary", ""),
                    url=e.get("link", ""),
                    created_at=ts,
                    feed_name=feed_name))
        if not posts and failures:
            raise RuntimeError("all feeds failed: " + "; ".join(failures)[:250])
        self.last_failures = failures
        return posts
