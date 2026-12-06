"""Domain models for GigSonar."""
from __future__ import annotations

import time
from dataclasses import dataclass, field, asdict
from typing import Any


@dataclass
class RawPost:
    """Unified shape every source returns."""
    source: str            # freelancer | hackernews | rss | reddit | demo
    external_id: str       # stable id within the source
    title: str
    body: str
    url: str
    author: str = ""
    created_at: float = field(default_factory=time.time)  # unix ts
    budget_min: float | None = None
    budget_max: float | None = None
    currency: str = ""
    feed_name: str = ""    # sub-label, e.g. feed title or query


@dataclass
class Lead:
    id: int | None
    source: str
    external_id: str
    title: str
    body: str
    url: str
    author: str
    created_at: float
    budget_min: float | None
    budget_max: float | None
    currency: str
    feed_name: str
    score: int
    explanation: list[dict[str, Any]]   # [{rule, points, detail}]
    matched_keywords: list[str]
    status: str = "new"    # new | contacted | won | skipped | archived
    is_sample: bool = False
    first_seen: float = field(default_factory=time.time)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AlertLog:
    lead_id: int
    channel: str           # telegram | discord
    sent_at: float = field(default_factory=time.time)
    ok: bool = True
    error: str = ""
