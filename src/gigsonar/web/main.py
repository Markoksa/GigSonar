"""GigSonar web app: dashboard, REST-ish endpoints, SSE live radar, scheduler."""
from __future__ import annotations

import asyncio
import json
import logging
import time
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from ..alerts.discord import DiscordAlerter
from ..alerts.telegram import TelegramAlerter, TelegramUpdatePoller
from ..config import Settings, load_settings
from ..db import DB
from ..pipeline import Pipeline, seed_default_keywords
from ..sources.freelancer import FreelancerSource
from ..sources.hackernews import HackerNewsSource
from ..sources.rss import DEFAULT_FEEDS, RSSSource
from ..sources.reddit import RedditSource

log = logging.getLogger("gigsonar")
HERE = Path(__file__).parent

SOURCE_LABELS = {
    "freelancer": "Freelancer.com",
    "hackernews": "Hacker News",
    "rss": "RSS job feeds",
    "reddit": "Reddit (optional)",
}

app = FastAPI(title="GigSonar", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
templates = Jinja2Templates(directory=str(HERE / "templates"))
_SRC_LABELS = {"freelancer": "Freelancer.com", "hackernews": "Hacker News", "rss": "RSS feed", "reddit": "Reddit", "sample": "Sample"}


def _srclabel(lead) -> str:
    base = _SRC_LABELS.get(lead.source, str(lead.source).title())
    fn = (lead.feed_name or "").strip()
    if fn.startswith("query:"):
        return f"{base} · {fn[6:]}"
    if fn and fn.lower() not in (str(lead.source).lower(), base.lower()):
        return f"{base} · {fn}" if lead.source != "rss" else fn
    return base


def _clean(text) -> str:
    import html as _h, re as _re
    t = _re.sub(r"<(br|/p|/div|/li|/h\d)[^>]*>", " ", str(text or ""), flags=_re.I)
    t = _re.sub(r"<[^>]+>", "", t)
    return _re.sub(r"\s+", " ", _h.unescape(t)).strip()


templates.env.filters["clean"] = _clean
templates.env.globals["srclabel"] = _srclabel
templates.env.globals["src_names"] = _SRC_LABELS
templates.env.globals["hot_t"] = lambda: state.settings.hot_threshold


class State:
    settings: Settings
    db: DB
    pipeline: Pipeline
    sources: list
    sse_queues: list[asyncio.Queue] = []
    scheduler = None
    tg_poller: TelegramUpdatePoller | None = None


state = State()


def build_sources() -> list:
    s, db = state.settings, state.db
    def on(name, default=True):
        v = db.get_setting(f"src_{name}", "")
        return (v != "0") if v else default
    out = []
    if s.source_freelancer_enabled and on("freelancer"):
        out.append(FreelancerSource(queries=[q.strip() for q in s.freelancer_queries.split(",") if q.strip()]))
    if s.source_hackernews_enabled and on("hackernews"):
        out.append(HackerNewsSource())
    if s.source_rss_enabled and on("rss"):
        extra = [f.strip() for f in s.rss_feeds.split(",") if f.strip()]
        out.append(RSSSource(feeds=list(DEFAULT_FEEDS) + [(x, x) for x in extra]))
    if s.source_reddit_enabled and on("reddit", False) and s.reddit_client_id:
        out.append(RedditSource(s.reddit_client_id, s.reddit_client_secret, s.reddit_user_agent,
                                [x.strip() for x in s.reddit_subreddits.split(",") if x.strip()]))
    return out


async def sweep() -> list[dict]:
    reports = []
    for src in build_sources():
        reports.append(await state.pipeline.run_source(src))
    log.info("sweep: %s", json.dumps(reports))
    return reports


async def broadcast_lead(lead) -> None:
    html = templates.get_template("partials/lead_card.html").render(
        lead=lead, now=time.time(), fresh=True)
    for q in list(state.sse_queues):
        q.put_nowait(html)


@app.on_event("startup")
async def startup() -> None:
    state.settings = load_settings()
    state.db = DB(state.settings.db_path)
    state.db.set_setting("onboarded", state.db.get_setting("onboarded", "0"))
    alerters = [TelegramAlerter(state.settings.telegram_bot_token, state.settings.telegram_chat_id, db=state.db),
                DiscordAlerter(state.settings.discord_webhook_url)]
    state.pipeline = Pipeline(state.db, state.settings, alerters)
    state.pipeline.on_new_lead = broadcast_lead
    _sync_saved_settings()
    if state.settings.telegram_bot_token:
        state.tg_poller = TelegramUpdatePoller(state.settings.telegram_bot_token, state.db)
        state.tg_poller.start()
    from apscheduler.schedulers.asyncio import AsyncIOScheduler
    state.scheduler = AsyncIOScheduler()
    state.scheduler.add_job(sweep, "interval",
                            minutes=int(state.db.get_setting("sweep_minutes", state.settings.sweep_interval_minutes)),
                            id="sweep", next_run_time=None)
    state.scheduler.start()


@app.on_event("shutdown")
async def shutdown() -> None:
    if state.scheduler:
        state.scheduler.shutdown(wait=False)
    if state.tg_poller:
        await state.tg_poller.stop()


def _sync_saved_settings() -> None:
    s, db = state.settings, state.db
    for key, attr, cast in [("hot_threshold", "hot_threshold", int),
                            ("max_alerts_per_hour", "max_alerts_per_hour", int),
                            ("quiet_from", "quiet_hours_start", int),
                            ("quiet_to", "quiet_hours_end", int)]:
        v = db.get_setting(key, "")
        if v:
            try:
                setattr(s, attr, cast(v))
            except ValueError:
                pass


def _ctx(request: Request, page: str) -> dict:
    return {"request": request, "page": page,
            "theme": state.db.get_setting("theme", "dark"),
            "new_count": state.db.conn.execute("SELECT COUNT(*) c FROM leads WHERE status='new'").fetchone()["c"]}


# ---------------- pages ----------------
@app.get("/", response_class=HTMLResponse)
async def radar(request: Request):
    if not state.db.list_keywords():
        return RedirectResponse("/onboarding", 303)
    now = time.time()
    leads = state.db.list_leads(min_score=0, limit=150)
    conn = state.db.conn
    new_24h = conn.execute("SELECT COUNT(*) c FROM leads WHERE first_seen > ?", (now - 86400,)).fetchone()["c"]
    hot = conn.execute("SELECT COUNT(*) c FROM leads WHERE score >= ?", (state.settings.hot_threshold,)).fetchone()["c"]
    budgets = [r["b"] for r in conn.execute("SELECT budget_max b FROM leads WHERE budget_max IS NOT NULL ORDER BY b").fetchall()]
    median = f"${budgets[len(budgets)//2]:,.0f}" if budgets else None
    alerts_24h = conn.execute("SELECT COUNT(*) c FROM alert_log WHERE sent_at > ? AND ok=1", (now - 86400,)).fetchone()["c"]
    stats = {"new_24h": new_24h, "hot": hot, "median_budget": median, "alerts_24h": alerts_24h}
    chip_terms = [k["phrase"] for k in state.db.list_keywords() if k["kind"] == "include"][:6]
    return templates.TemplateResponse(request, "radar.html", _ctx(request, "radar") |
                                      {"leads": leads, "now": now, "stats": stats, "total": len(leads), "chip_terms": chip_terms,
             "hot_threshold": state.settings.hot_threshold})


@app.get("/onboarding", response_class=HTMLResponse)
async def onboarding(request: Request):
    if state.db.list_keywords():
        return RedirectResponse("/", 303)
    return templates.TemplateResponse(request, "onboarding.html")


@app.post("/onboarding/start")
async def onboarding_start(request: Request):
    form = await request.form()
    kws = [k.strip() for k in str(form.get("keywords", "")).split(",") if k.strip()]
    for kw in kws:
        state.db.upsert_keyword(kw, 10, "include")
    for kw in [k.strip() for k in str(form.get("excludes", "")).split(",") if k.strip()]:
        state.db.upsert_keyword(kw, 0, "exclude")
    seed_default_keywords(state.db)  # adds intent + stock excludes without touching user keywords
    state.db.set_setting("onboarded", "1")
    asyncio.create_task(sweep())
    return RedirectResponse("/", 303)


@app.get("/pipeline", response_class=HTMLResponse)
async def pipeline_page(request: Request):
    cols = {st: state.db.list_leads(status=st, limit=100)
            for st in ["new", "contacted", "negotiating", "won", "skipped"]}
    return templates.TemplateResponse(request, "pipeline.html", _ctx(request, "pipeline") | {"cols": cols})


@app.get("/keywords", response_class=HTMLResponse)
async def keywords_page(request: Request):
    kws = state.db.list_keywords()
    include = [{"id": k["id"], "term": k["phrase"]} for k in kws if k["kind"] in ("include", "intent")]
    exclude = [{"id": k["id"], "term": k["phrase"]} for k in kws if k["kind"] == "exclude"]
    return templates.TemplateResponse(request, "keywords.html", _ctx(request, "keywords") |
                                      {"include": include, "exclude": exclude})


@app.post("/keywords/add")
async def keywords_add(request: Request):
    form = await request.form()
    term, kind = str(form.get("term", "")).strip(), str(form.get("kind", "include"))
    if term:
        state.db.upsert_keyword(term, 10 if kind == "include" else 0, kind)
    return RedirectResponse("/keywords", 303)


@app.post("/keywords/del/{kid}")
async def keywords_del(kid: int):
    state.db.delete_keyword(kid)
    return RedirectResponse("/keywords", 303)


@app.get("/sources", response_class=HTMLResponse)
async def sources_page(request: Request):
    rows = {r["name"]: r for r in state.db.list_sources()}
    out = []
    for name, label in SOURCE_LABELS.items():
        r = rows.get(name, {})
        enabled = state.db.get_setting(f"src_{name}", "")
        enabled = (enabled != "0") if enabled else (name != "reddit")
        ls = r.get("last_sweep")
        out.append({"name": name, "label": label, "enabled": enabled,
                    "last_sweep": time.strftime("%H:%M", time.localtime(ls)) if ls else "never",
                    "leads_total": r.get("leads_total", 0), "last_error": "" if r.get("last_ok", 1) else r.get("last_error", "")})
    return templates.TemplateResponse(request, "sources.html", _ctx(request, "sources") | {"sources": out})


@app.post("/sources/add")
async def sources_add(request: Request):
    form = await request.form()
    url = str(form.get("url", "")).strip()
    if url:
        extra = [f.strip() for f in state.settings.rss_feeds.split(",") if f.strip()]
        if url not in extra:
            extra.append(url)
        state.settings.rss_feeds = ",".join(extra)
        state.db.set_setting("rss_feeds_extra", state.settings.rss_feeds)
    return RedirectResponse("/sources", 303)


@app.post("/api/sources/{name}/toggle")
async def source_toggle(name: str):
    cur = state.db.get_setting(f"src_{name}", "")
    enabled = (cur != "0") if cur else (name != "reddit")
    state.db.set_setting(f"src_{name}", "0" if enabled else "1")
    state.db.set_source_enabled(name, not enabled)
    return {"ok": True}


@app.get("/analytics", response_class=HTMLResponse)
async def analytics_page(request: Request):
    conn, now = state.db.conn, time.time()
    days = []
    for i in range(13, -1, -1):
        lt = time.localtime(now - i * 86400)
        t0 = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1))  # local midnight, today is i=0
        r = conn.execute("SELECT COUNT(*) c, COALESCE(SUM(score>=?),0) hot, COALESCE(AVG(score),0) avg FROM leads WHERE created_at >= ? AND created_at < ?",
                         (state.settings.hot_threshold, t0, t0 + 86400)).fetchone()
        days.append({"day": time.strftime("%d %b", time.localtime(t0)), "n": r["c"], "hot": r["hot"] > 0, "avg": r["avg"]})
    peak = max(days, key=lambda d: d["n"])
    mx = max([d["n"] for d in days] + [1])
    per_day = [{"day": d["day"], "n": d["n"], "hot": d["hot"], "pct": max(3, round(100 * d["n"] / mx))} for d in days]
    # Average score line: only days that have posts, spread evenly, so empty days never drag it to zero.
    have = [d for d in days if d["n"] > 0]
    if len(have) >= 2:
        lo, hi = min(d["avg"] for d in have), max(d["avg"] for d in have)
        lo, hi = max(0, lo - 8), min(100, max(hi + 8, lo + 20))
        pts = " ".join(f"{round(300*i/(len(have)-1))},{74 - round(68*(d['avg']-lo)/(hi-lo))}" for i, d in enumerate(have))
        spark_note = f"Average score ranges from {round(min(d['avg'] for d in have))} to {round(max(d['avg'] for d in have))} across {len(have)} days with posts."
    else:
        pts, spark_note = "", ""
    leads = state.db.list_leads(limit=1000)
    kwc: dict[str, int] = {}
    for lead in leads:
        for kw in lead.matched_keywords:
            kwc[kw] = kwc.get(kw, 0) + 1
    top = sorted(kwc.items(), key=lambda kv: -kv[1])[:6]
    kmax = top[0][1] if top else 1
    top_kw = [{"term": t, "n": n, "pct": round(100 * n / kmax)} for t, n in top]
    bysrc: dict[str, int] = {}
    for lead in leads:
        lbl = _srclabel(lead).split(" · ")[0]
        bysrc[lbl] = bysrc.get(lbl, 0) + 1
    bs = sorted(bysrc.items(), key=lambda kv: -kv[1])[:6]
    bmax = bs[0][1] if bs else 1
    by_source = [{"name": t, "n": n, "pct": round(100 * n / bmax)} for t, n in bs]
    return templates.TemplateResponse(request, "analytics.html", _ctx(request, "analytics") |
                                      {"per_day": per_day, "spark": pts, "spark_note": spark_note, "peak": peak, "top_kw": top_kw, "by_source": by_source})


@app.get("/settings", response_class=HTMLResponse)
async def settings_page(request: Request):
    s = state.settings
    cfg = {"sweep_minutes": int(state.db.get_setting("sweep_minutes", s.sweep_interval_minutes)),
           "hot_threshold": s.hot_threshold, "max_alerts_per_hour": s.max_alerts_per_hour,
           "quiet_from": state.db.get_setting("quiet_from", s.quiet_hours_start or ""),
           "quiet_to": state.db.get_setting("quiet_to", s.quiet_hours_end or ""),
           "telegram_configured": s.telegram_configured, "telegram_waiting": bool(s.telegram_bot_token and not s.telegram_chat_id), "discord_configured": s.discord_configured}
    return templates.TemplateResponse(request, "settings.html", _ctx(request, "settings") | {"cfg": cfg})


@app.post("/settings/save")
async def settings_save(request: Request):
    form = await request.form()
    db, s = state.db, state.settings
    sweep_min = int(form.get("sweep_minutes", s.sweep_interval_minutes))
    db.set_setting("sweep_minutes", str(sweep_min))
    s.hot_threshold = int(form.get("hot_threshold", s.hot_threshold))
    s.max_alerts_per_hour = int(form.get("max_alerts_per_hour", s.max_alerts_per_hour))
    for key, attr in [("quiet_from", "quiet_hours_start"), ("quiet_to", "quiet_hours_end")]:
        v = str(form.get(key, "")).strip()
        db.set_setting(key, v)
        setattr(s, attr, int(v) if v.isdigit() else None)
    db.set_setting("hot_threshold", str(s.hot_threshold))
    db.set_setting("max_alerts_per_hour", str(s.max_alerts_per_hour))
    if state.scheduler and state.scheduler.get_job("sweep"):
        state.scheduler.reschedule_job("sweep", trigger="interval", minutes=sweep_min)
    return RedirectResponse("/settings", 303)


# ---------------- partials / api ----------------
@app.get("/partials/drawer/{lead_id}", response_class=HTMLResponse)
async def drawer(request: Request, lead_id: int):
    lead = state.db.get_lead(lead_id)
    if not lead:
        return HTMLResponse("", 404)
    return templates.TemplateResponse(request, "partials/drawer.html", {"lead": lead, "now": time.time()})


@app.post("/api/leads/{lead_id}/status")
async def lead_status(request: Request, lead_id: int):
    st = ""
    ctype = request.headers.get("content-type", "")
    if "json" in ctype:
        st = (await request.json()).get("status", "")
    else:
        st = str((await request.form()).get("status", ""))
    if st in ("new", "contacted", "negotiating", "won", "skipped"):
        state.db.set_status(lead_id, st)
    if request.headers.get("hx-request"):
        lead = state.db.get_lead(lead_id)
        return templates.TemplateResponse(request, "partials/drawer.html", {"lead": lead, "now": time.time()})
    return {"ok": True, "status": st}


@app.post("/api/sweep")
async def api_sweep():
    asyncio.create_task(sweep())
    return RedirectResponse("/", 303)


@app.post("/api/theme")
async def api_theme(request: Request):
    body = await request.json()
    if body.get("theme") in ("dark", "light"):
        state.db.set_setting("theme", body["theme"])
    return {"ok": True}


@app.post("/demo/load")
async def demo_load():
    from ..demo.seed import seed_demo
    seed_demo(state.db)
    return RedirectResponse("/", 303)


@app.post("/data/reset")
async def data_reset():
    conn = state.db.conn
    for tbl in ("leads", "alert_log"):
        conn.execute(f"DELETE FROM {tbl}")
    conn.commit()
    return RedirectResponse("/", 303)


@app.get("/events")
async def events(request: Request):
    q: asyncio.Queue = asyncio.Queue()
    state.sse_queues.append(q)

    async def gen():
        try:
            while True:
                if await request.is_disconnected():
                    break
                try:
                    html = await asyncio.wait_for(q.get(), timeout=25)
                    payload = html.replace("\n", " ")
                    yield f"event: lead\ndata: {payload}\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            if q in state.sse_queues:
                state.sse_queues.remove(q)

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
