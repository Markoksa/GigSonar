"""SQLite storage. Bootstrap schema is applied idempotently; Alembic handles
future migrations (see alembic/)."""
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path

from .models import Lead, AlertLog

SCHEMA = """
CREATE TABLE IF NOT EXISTS leads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT NOT NULL,
    external_id TEXT NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    url TEXT NOT NULL,
    author TEXT DEFAULT '',
    created_at REAL NOT NULL,
    budget_min REAL,
    budget_max REAL,
    currency TEXT DEFAULT '',
    feed_name TEXT DEFAULT '',
    score INTEGER NOT NULL DEFAULT 0,
    explanation TEXT NOT NULL DEFAULT '[]',
    matched_keywords TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL DEFAULT 'new',
    is_sample INTEGER NOT NULL DEFAULT 0,
    first_seen REAL NOT NULL,
    url_hash TEXT NOT NULL DEFAULT '',
    UNIQUE(source, external_id)
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_leads_urlhash ON leads(url_hash) WHERE url_hash != '';
CREATE INDEX IF NOT EXISTS idx_leads_status ON leads(status);
CREATE INDEX IF NOT EXISTS idx_leads_score ON leads(score);
CREATE INDEX IF NOT EXISTS idx_leads_first_seen ON leads(first_seen);

CREATE TABLE IF NOT EXISTS keywords (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    phrase TEXT NOT NULL UNIQUE,
    weight INTEGER NOT NULL DEFAULT 10,
    kind TEXT NOT NULL DEFAULT 'include',   -- include | intent | exclude
    enabled INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS sources (
    name TEXT PRIMARY KEY,
    enabled INTEGER NOT NULL DEFAULT 1,
    last_sweep REAL,
    last_ok INTEGER NOT NULL DEFAULT 1,
    last_error TEXT DEFAULT '',
    leads_total INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS alert_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lead_id INTEGER NOT NULL REFERENCES leads(id),
    channel TEXT NOT NULL,
    sent_at REAL NOT NULL,
    ok INTEGER NOT NULL DEFAULT 1,
    error TEXT DEFAULT '',
    UNIQUE(lead_id, channel)
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


class DB:
    def __init__(self, path: str | Path = ":memory:"):
        self.conn = sqlite3.connect(str(path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    # ---------- leads ----------
    def insert_lead(self, lead: Lead, url_hash: str = "") -> int | None:
        """Insert, deduping on (source, external_id) and url_hash. Returns id or None if dup."""
        cur = self.conn.cursor()
        if url_hash:
            row = cur.execute("SELECT id FROM leads WHERE url_hash = ? AND url_hash != ''", (url_hash,)).fetchone()
            if row:
                return None
        try:
            cur.execute(
                """INSERT INTO leads (source, external_id, title, body, url, author, created_at,
                    budget_min, budget_max, currency, feed_name, score, explanation, matched_keywords,
                    status, is_sample, first_seen, url_hash)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (lead.source, lead.external_id, lead.title, lead.body, lead.url, lead.author,
                 lead.created_at, lead.budget_min, lead.budget_max, lead.currency, lead.feed_name,
                 lead.score, json.dumps(lead.explanation), json.dumps(lead.matched_keywords),
                 lead.status, int(lead.is_sample), lead.first_seen, url_hash))
            self.conn.commit()
            return cur.lastrowid
        except sqlite3.IntegrityError:
            return None

    def _row_to_lead(self, r: sqlite3.Row) -> Lead:
        return Lead(id=r["id"], source=r["source"], external_id=r["external_id"], title=r["title"],
                    body=r["body"], url=r["url"], author=r["author"], created_at=r["created_at"],
                    budget_min=r["budget_min"], budget_max=r["budget_max"], currency=r["currency"],
                    feed_name=r["feed_name"], score=r["score"], explanation=json.loads(r["explanation"]),
                    matched_keywords=json.loads(r["matched_keywords"]), status=r["status"],
                    is_sample=bool(r["is_sample"]), first_seen=r["first_seen"])

    def get_lead(self, lead_id: int) -> Lead | None:
        r = self.conn.execute("SELECT * FROM leads WHERE id = ?", (lead_id,)).fetchone()
        return self._row_to_lead(r) if r else None

    def list_leads(self, status: str | None = None, min_score: int = 0, source: str | None = None,
                   limit: int = 200, include_samples: bool = True) -> list[Lead]:
        q, args = "SELECT * FROM leads WHERE score >= ?", [min_score]
        if status:
            q += " AND status = ?"; args.append(status)
        if source:
            q += " AND source = ?"; args.append(source)
        if not include_samples:
            q += " AND is_sample = 0"
        q += " ORDER BY score DESC, first_seen DESC LIMIT ?"; args.append(limit)
        return [self._row_to_lead(r) for r in self.conn.execute(q, args).fetchall()]

    def set_status(self, lead_id: int, status: str) -> None:
        self.conn.execute("UPDATE leads SET status = ? WHERE id = ?", (status, lead_id))
        self.conn.commit()

    def count_by_status(self) -> dict[str, int]:
        rows = self.conn.execute("SELECT status, COUNT(*) c FROM leads GROUP BY status").fetchall()
        return {r["status"]: r["c"] for r in rows}

    def stats_today(self) -> dict:
        day_start = time.time() - (time.time() % 86400)
        r = self.conn.execute(
            "SELECT COUNT(*) c, COALESCE(SUM(score>=75),0) hot FROM leads WHERE first_seen >= ?",
            (day_start,)).fetchone()
        contacted = self.conn.execute("SELECT COUNT(*) c FROM leads WHERE status = 'contacted'").fetchone()["c"]
        won = self.conn.execute("SELECT COUNT(*) c FROM leads WHERE status = 'won'").fetchone()["c"]
        return {"new_today": r["c"], "hot_today": r["hot"], "contacted": contacted, "won": won}

    # ---------- keywords ----------
    def list_keywords(self, enabled_only: bool = False) -> list[dict]:
        q = "SELECT * FROM keywords" + (" WHERE enabled = 1" if enabled_only else "") + " ORDER BY weight DESC"
        return [dict(r) for r in self.conn.execute(q).fetchall()]

    def upsert_keyword(self, phrase: str, weight: int, kind: str = "include") -> None:
        self.conn.execute(
            "INSERT INTO keywords (phrase, weight, kind) VALUES (?,?,?) "
            "ON CONFLICT(phrase) DO UPDATE SET weight=excluded.weight, kind=excluded.kind, enabled=1",
            (phrase, weight, kind))
        self.conn.commit()

    def delete_keyword(self, kid: int) -> None:
        self.conn.execute("DELETE FROM keywords WHERE id = ?", (kid,)); self.conn.commit()

    # ---------- sources ----------
    def touch_source(self, name: str, ok: bool, error: str = "", new_leads: int = 0) -> None:
        self.conn.execute(
            "INSERT INTO sources (name, enabled, last_sweep, last_ok, last_error, leads_total) VALUES (?,?,?,?,?,?) "
            "ON CONFLICT(name) DO UPDATE SET last_sweep=excluded.last_sweep, last_ok=excluded.last_ok, "
            "last_error=excluded.last_error, leads_total=leads_total+excluded.leads_total",
            (name, 1, time.time(), int(ok), error, new_leads))
        self.conn.commit()

    def list_sources(self) -> list[dict]:
        return [dict(r) for r in self.conn.execute("SELECT * FROM sources ORDER BY name").fetchall()]

    def set_source_enabled(self, name: str, enabled: bool) -> None:
        self.conn.execute(
            "INSERT INTO sources (name, enabled) VALUES (?,?) "
            "ON CONFLICT(name) DO UPDATE SET enabled=excluded.enabled", (name, int(enabled)))
        self.conn.commit()

    # ---------- alerts ----------
    def log_alert(self, alert: AlertLog) -> bool:
        """True if logged (first time), False if this lead+channel already alerted."""
        try:
            self.conn.execute("INSERT INTO alert_log (lead_id, channel, sent_at, ok, error) VALUES (?,?,?,?,?)",
                              (alert.lead_id, alert.channel, alert.sent_at, int(alert.ok), alert.error))
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False

    def alerts_last_hour(self) -> int:
        return self.conn.execute("SELECT COUNT(*) c FROM alert_log WHERE sent_at > ?",
                                 (time.time() - 3600,)).fetchone()["c"]

    # ---------- settings ----------
    def get_setting(self, key: str, default: str = "") -> str:
        r = self.conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return r["value"] if r else default

    def set_setting(self, key: str, value: str) -> None:
        self.conn.execute("INSERT INTO settings (key, value) VALUES (?,?) "
                          "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()
