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


def test_spend_prizes_uses_5_euro_blocks():
    from database import SessionLocal
    from models.user import User
    from models.prize_pool import PrizePool
    from services.payment_service import spend_prizes_on_users

    db = SessionLocal()
    try:
        # Ensure 5 active non-admin users exist
        from services.auth_service import create_user
        existing_non_admin = db.query(User).filter(User.is_admin == False, User.is_active == True).all()
        for i in range(len(existing_non_admin), 5):
            create_user(db, username=f"blockuser_{i}", email=f"block_{i}@test.local", password="x")

        active_users = db.query(User).filter(User.is_admin == False, User.is_active == True).all()
        n = len(active_users)

        pool = db.query(PrizePool).order_by(PrizePool.id).first()
        if pool is None:
            pool = PrizePool(available=0.0, caixa=0.0)
            db.add(pool)
        pool.caixa = float(n * 2 + 1)  # e.g. 11€ for 5 users -> 2 blocks of 5€ = 10€, 1€ left
        db.commit()

        result = spend_prizes_on_users(db)
        assert result["distributed"] == float(n * 2)
        assert result["remaining_caixa"] == 1.0
        assert result["users_paid"] == n
    finally:
        db.close()
