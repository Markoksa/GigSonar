"""Discord alerts via a webhook embed."""
from __future__ import annotations

import httpx

from ..models import Lead


class DiscordAlerter:
    channel = "discord"

    def __init__(self, webhook_url: str):
        self.webhook_url = webhook_url

    @property
    def configured(self) -> bool:
        return bool(self.webhook_url)

    async def send(self, lead: Lead) -> None:
        budget = ""
        if lead.budget_max:
            cur = lead.currency or "USD"
            budget = f"{cur} {lead.budget_min:,.0f}-{lead.budget_max:,.0f}" if lead.budget_min else f"{cur} {lead.budget_max:,.0f}"
        embed = {
            "title": f"{lead.score}/100 - {lead.title}"[:250],
            "url": lead.url,
            "color": 0x7C8CFF,
            "fields": [
                {"name": "Source", "value": lead.source, "inline": True},
                {"name": "Budget", "value": budget or "not stated", "inline": True},
                {"name": "Matched", "value": ", ".join(lead.matched_keywords[:4]) or "-", "inline": True},
            ],
        }
        async with httpx.AsyncClient(timeout=15.0) as client:
            r = await client.post(self.webhook_url, json={"embeds": [embed]})
            r.raise_for_status()
