"""Telegram alerts via the Bot API: message with inline buttons, and a lightweight
getUpdates poller so the Contacted / Skip buttons change lead state in the app."""
from __future__ import annotations

import asyncio

import httpx

from ..models import Lead


def _lead_text(lead: Lead) -> str:
    lines = [f"Hot lead - {lead.score}/100", "", lead.title]
    if lead.budget_max:
        cur = lead.currency or "USD"
        lines.append(f"{cur} {lead.budget_min:,.0f}-{lead.budget_max:,.0f}" if lead.budget_min
                     else f"{cur} {lead.budget_max:,.0f}")
    if lead.matched_keywords:
        lines.append("Matched: " + ", ".join(lead.matched_keywords[:4]))
    lines.append(f"Source: {lead.source}")
    return "\n".join(lines)[:900]


class TelegramAlerter:
    channel = "telegram"

    def __init__(self, bot_token: str, chat_id: str, db=None):
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.db = db  # optional: falls back to a chat id discovered by the poller
        self.api = f"https://api.telegram.org/bot{bot_token}"

    @property
    def resolved_chat_id(self) -> str:
        if self.chat_id:
            return self.chat_id
        if self.db is not None:
            return self.db.get_setting("telegram_chat_id", "")
        return ""

    @property
    def configured(self) -> bool:
        return bool(self.bot_token and self.resolved_chat_id)

    async def send(self, lead: Lead) -> None:
        keyboard = {"inline_keyboard": [[
            {"text": "Open post", "url": lead.url},
            {"text": "Contacted", "callback_data": f"contacted:{lead.id}"},
            {"text": "Skip", "callback_data": f"skip:{lead.id}"},
        ]]}
        async with httpx.AsyncClient(timeout=15.0) as client:
            r = await client.post(f"{self.api}/sendMessage", json={
                "chat_id": self.resolved_chat_id, "text": _lead_text(lead), "reply_markup": keyboard,
                "disable_web_page_preview": True})
            r.raise_for_status()
            data = r.json()
            if not data.get("ok"):
                raise RuntimeError(f"telegram error: {data!r:.200}")


class TelegramUpdatePoller:
    """Long-polls getUpdates and applies button actions to lead statuses."""

    def __init__(self, bot_token: str, db):
        self.api = f"https://api.telegram.org/bot{bot_token}"
        self.db = db
        self._offset = 0
        self._task: asyncio.Task | None = None

    async def _loop(self) -> None:
        async with httpx.AsyncClient(timeout=40.0) as client:
            while True:
                try:
                    r = await client.get(f"{self.api}/getUpdates",
                                         params={"offset": self._offset, "timeout": 30})
                    data = r.json()
                    for upd in data.get("result", []):
                        self._offset = upd["update_id"] + 1
                        msg = upd.get("message") or upd.get("edited_message")
                        if msg and not self.db.get_setting("telegram_chat_id", ""):
                            chat_id = str(msg.get("chat", {}).get("id", ""))
                            if chat_id:
                                self.db.set_setting("telegram_chat_id", chat_id)
                        cq = upd.get("callback_query")
                        if not cq:
                            continue
                        action, _, lead_id = (cq.get("data") or "").partition(":")
                        if action in ("contacted", "skip") and lead_id.isdigit():
                            self.db.set_status(int(lead_id), "contacted" if action == "contacted" else "skipped")
                        await client.post(f"{self.api}/answerCallbackQuery", json={
                            "callback_query_id": cq["id"], "text": "Status updated"})
                except Exception:
                    await asyncio.sleep(10)

    def start(self) -> None:
        self._task = asyncio.create_task(self._loop())

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
