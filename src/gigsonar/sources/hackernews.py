"""Hacker News via the official Algolia HN Search API (free, no auth, 10k req/hr per IP)."""
from __future__ import annotations

import time

import httpx

from ..models import RawPost
from .base import Source

API = "https://hn.algolia.com/api/v1/search_by_date"


class HackerNewsSource(Source):
    name = "hackernews"

    def __init__(self, queries: list[str] | None = None, days: int = 3):
        self.queries = queries or ["need a bot", "looking for someone to build",
                                   "hire a freelance", "paid scraper", "who is hiring freelance"]
        self.days = days

    async def fetch(self) -> list[RawPost]:
        since = int(time.time()) - self.days * 86400
        posts: list[RawPost] = []
        async with httpx.AsyncClient(timeout=20.0, headers={"User-Agent": "gigsonar/1.0"}) as client:
            for q in self.queries:
                r = await client.get(API, params={
                    "query": q, "tags": "(story,comment)",
                    "numericFilters": f"created_at_i>{since}", "hitsPerPage": 50})
                r.raise_for_status()
                for h in r.json().get("hits", []):
                    title = h.get("title") or ""
                    body = h.get("comment_text") or h.get("story_text") or ""
                    oid = h.get("objectID")
                    if not title and h.get("story_title"):
                        title = f"Re: {h['story_title']}"
                    posts.append(RawPost(
                        source=self.name,
                        external_id=str(oid),
                        title=title.strip() or "(comment)",
                        body=body,
                        url=f"https://news.ycombinator.com/item?id={oid}",
                        author=h.get("author") or "",
                        created_at=float(h.get("created_at_i") or time.time()),
                        feed_name=f"query:{q}"))
        return posts
