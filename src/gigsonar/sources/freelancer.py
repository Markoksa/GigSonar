"""Freelancer.com public projects API (official, no account needed).

https://developers.freelancer.com - active-project search is public and free.
We poll a small set of niche queries and keep only what is new to us; dedupe
happens downstream in the pipeline.
"""
from __future__ import annotations

import time

import httpx

from ..models import RawPost
from .base import Source

API = "https://www.freelancer.com/api/projects/0.1/projects/active"


class FreelancerSource(Source):
    name = "freelancer"

    def __init__(self, queries: list[str] | None = None, limit: int = 50):
        self.queries = queries or ["telegram bot", "discord bot", "scraper", "automation", "fastapi"]
        self.limit = limit

    async def fetch(self) -> list[RawPost]:
        posts: list[RawPost] = []
        async with httpx.AsyncClient(timeout=20.0, headers={"User-Agent": "gigsonar/1.0"}) as client:
            for q in self.queries:
                r = await client.get(API, params={
                    "query": q, "limit": self.limit, "compact": "true",
                    "sort_field": "time_submitted", "reverse_sort": "true"})
                r.raise_for_status()
                data = r.json()
                if data.get("status") != "success":
                    raise RuntimeError(f"freelancer api error: {data!r:.200}")
                for p in data.get("result", {}).get("projects", []):
                    budget = p.get("budget") or {}
                    cur = (p.get("currency") or {}).get("code", "")
                    seo = p.get("seo_url", "")
                    posts.append(RawPost(
                        source=self.name,
                        external_id=str(p["id"]),
                        title=(p.get("title") or "").strip(),
                        body=(p.get("preview_description") or p.get("description") or "").strip(),
                        url=f"https://www.freelancer.com/projects/{seo}" if seo else f"https://www.freelancer.com/projects/{p['id']}",
                        created_at=float(p.get("time_submitted") or time.time()),
                        budget_min=budget.get("minimum"),
                        budget_max=budget.get("maximum"),
                        currency=cur,
                        feed_name=f'query:{q}'))
        return posts
