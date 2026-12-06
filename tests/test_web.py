"""End-to-end HTTP tests against the real app with a temp database."""
import importlib
import os
import sys

import pytest


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("GIGSONAR_DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setenv("GIGSONAR_SWEEP_INTERVAL_MINUTES", "60")
    import gigsonar.web.main as web
    importlib.reload(web)
    from fastapi.testclient import TestClient
    with TestClient(web.app) as c:
        yield c, web


def test_onboarding_redirect_then_radar(client):
    c, web = client
    r = c.get("/", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/onboarding"
    r = c.post("/onboarding/start", data={"keywords": "telegram bot", "excludes": "crypto"},
               follow_redirects=False)
    assert r.status_code == 303
    r = c.get("/")
    assert r.status_code == 200 and "Radar" in r.text


def test_all_pages_render(client):
    c, _ = client
    c.post("/onboarding/start", data={"keywords": "telegram bot", "excludes": ""})
    c.post("/demo/load", follow_redirects=False)
    for page in ("/", "/pipeline", "/keywords", "/sources", "/analytics", "/settings"):
        assert c.get(page).status_code == 200, page


def test_demo_leads_are_labeled(client):
    c, _ = client
    c.post("/onboarding/start", data={"keywords": "telegram bot", "excludes": ""})
    c.post("/demo/load", follow_redirects=False)
    html = c.get("/").text
    assert "SAMPLE" in html


def test_drawer_and_status_flow(client):
    c, web = client
    c.post("/onboarding/start", data={"keywords": "telegram bot", "excludes": ""})
    c.post("/demo/load", follow_redirects=False)
    lead = web.state.db.list_leads(limit=1)[0]
    r = c.get(f"/partials/drawer/{lead.id}")
    assert r.status_code == 200 and "Why" in r.text
    r = c.post(f"/api/leads/{lead.id}/status", json={"status": "contacted"})
    assert r.json()["ok"] is True
    assert web.state.db.get_lead(lead.id).status == "contacted"


def test_keyword_add_delete(client):
    c, web = client
    c.post("/onboarding/start", data={"keywords": "telegram bot", "excludes": ""})
    c.post("/keywords/add", data={"term": "django", "kind": "include"}, follow_redirects=False)
    kws = web.state.db.list_keywords()
    assert any(k["phrase"] == "django" for k in kws)
    kid = [k["id"] for k in kws if k["phrase"] == "django"][0]
    c.post(f"/keywords/del/{kid}", follow_redirects=False)
    assert not any(k["phrase"] == "django" for k in web.state.db.list_keywords())


def test_settings_save_persists(client):
    c, web = client
    c.post("/onboarding/start", data={"keywords": "telegram bot", "excludes": ""})
    c.post("/settings/save", data={"sweep_minutes": "30", "hot_threshold": "70",
                                   "max_alerts_per_hour": "5", "quiet_from": "", "quiet_to": ""},
           follow_redirects=False)
    assert web.state.settings.hot_threshold == 70
    assert web.state.db.get_setting("sweep_minutes") == "30"


def test_reset_clears_data(client):
    c, web = client
    c.post("/onboarding/start", data={"keywords": "telegram bot", "excludes": ""})
    c.post("/demo/load", follow_redirects=False)
    assert web.state.db.list_leads()
    c.post("/data/reset", follow_redirects=False)
    assert web.state.db.list_leads() == []
