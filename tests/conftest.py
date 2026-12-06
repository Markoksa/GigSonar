import importlib

import pytest


@pytest.fixture()
def client2(tmp_path, monkeypatch):
    monkeypatch.setenv("GIGSONAR_DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setenv("GIGSONAR_SWEEP_INTERVAL_MINUTES", "60")
    import gigsonar.web.main as web
    importlib.reload(web)
    from fastapi.testclient import TestClient
    with TestClient(web.app) as c:
        yield c, web
