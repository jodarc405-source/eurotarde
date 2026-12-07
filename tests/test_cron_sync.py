from fastapi.testclient import TestClient
from main import app


def test_cron_update_draws_requires_secret(monkeypatch):
    from config import get_settings
    monkeypatch.setattr(get_settings(), "CRON_SECRET", "super-secret-token")

    client = TestClient(app)
    res_no_secret = client.post("/api/cron/update-draws")
    assert res_no_secret.status_code == 401

    res_wrong_secret = client.post(
        "/api/cron/update-draws",
        headers={"X-Cron-Secret": "wrong"},
    )
    assert res_wrong_secret.status_code == 401


def test_cron_update_draws_succeeds_with_secret(monkeypatch):
    from config import get_settings
    import services.scheduler as scheduler_mod

    monkeypatch.setattr(get_settings(), "CRON_SECRET", "super-secret-token")
    called = {"count": 0}
    monkeypatch.setattr(scheduler_mod, "update_draws", lambda: called.__setitem__("count", called["count"] + 1))

    client = TestClient(app)
    res = client.post(
        "/api/cron/update-draws",
        headers={"X-Cron-Secret": "super-secret-token"},
    )
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}
    assert called["count"] == 1
