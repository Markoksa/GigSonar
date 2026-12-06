"""Reddit source - OPTIONAL adapter, OFF by default.

Reddit's Data API free tier is for non-commercial use; commercial use needs a
separate agreement with Reddit (https://redditinc.com/policies/data-api-terms).
This adapter only activates when GIGSONAR_SOURCE_REDDIT_ENABLED=true AND valid
OAuth credentials are provided. There is intentionally no scraping fallback.
"""
from __future__ import annotations

import time

import httpx

from ..models import RawPost
from .base import Source


class RedditSource(Source):
    name = "reddit"
    default_enabled = False

    def __init__(self, client_id: str, client_secret: str, user_agent: str,
                 subreddits: list[str] | None = None, queries: list[str] | None = None):
        self.client_id = client_id
        self.client_secret = client_secret
        self.user_agent = user_agent
        self.subreddits = subreddits or ["forhire", "DoItForMe", "slavelabour"]
        self.queries = queries or ["discord bot", "telegram bot", "scraper"]

    async def _token(self, client: httpx.AsyncClient) -> str:
        r = await client.post("https://www.reddit.com/api/v1/access_token",
                              auth=(self.client_id, self.client_secret),
                              data={"grant_type": "client_credentials"},
                              headers={"User-Agent": self.user_agent})
        r.raise_for_status()
        return r.json()["access_token"]

    async def fetch(self) -> list[RawPost]:
        posts: list[RawPost] = []
        async with httpx.AsyncClient(timeout=20.0) as client:
            token = await self._token(client)
            headers = {"Authorization": f"Bearer {token}", "User-Agent": self.user_agent}
            for sub in self.subreddits:
                for q in self.queries:
                    r = await client.get(f"https://oauth.reddit.com/r/{sub}/search",
                                         params={"q": q, "restrict_sr": "true", "sort": "new",
                                                 "t": "week", "limit": 25},
                                         headers=headers)
                    r.raise_for_status()
                    for child in r.json().get("data", {}).get("children", []):
                        d = child.get("data", {})
                        posts.append(RawPost(
                            source=self.name,
                            external_id=d.get("id", ""),
                            title=(d.get("title") or "").strip(),
                            body=d.get("selftext", ""),
                            url="https://www.reddit.com" + d.get("permalink", ""),
                            author=d.get("author", ""),
                            created_at=float(d.get("created_utc") or time.time()),
                            feed_name=f"r/{sub}"))
        return posts
