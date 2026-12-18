import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_app
from app.extensions import db
from app.models.user import GuestSession, SiteVisitor, User


def run_bot_test_9():
    flask_app = create_app(skip_bootstrap=True)
    flask_app.config["TESTING"] = True
    backend_name = flask_app.config.get("DB_BACKEND", "unknown").upper()

    with flask_app.app_context():
        db.create_all()
        adm = User.query.filter((User.username == "bottest9_adm") | (User.email == "bottest9_adm@local.test")).first()
        adm_new = False
        if not adm:
            adm = User(username="bottest9_adm", email="bottest9_adm@local.test", display_name="Bot9Adm", role="admin", is_active=True)
            adm.set_password("Test@123456")
            db.session.add(adm)
            db.session.commit()
            adm_new = True
        adm_id = adm.id

    c_guest = flask_app.test_client()
    c_admin = flask_app.test_client()

    try:
        r_home = c_guest.get("/")
        assert r_home.status_code == 200
        with flask_app.app_context():
            assert SiteVisitor.query.count() >= 1

        r_enter = c_guest.post("/auth/guest", json={"display_name": "Bot9Visitor"})
        assert r_enter.status_code == 200

        assert c_guest.get("/admin/api/guests").status_code == 403

        c_admin.post("/auth/login", data={"identifier": "bottest9_adm", "password": "Test@123456"})
        r_guests = c_admin.get("/admin/api/guests?search=Bot9Visitor")
        assert r_guests.status_code == 200
        g_data = r_guests.get_json()
        assert g_data["ok"] is True and g_data["total"] >= 1
        assert any(item["display_name"] == "Bot9Visitor" for item in g_data["items"])

        print(f"Bot Test #9 [{backend_name}]: Theo doi khach ghe tham + Hien thi Khach vang lai trong Admin deu DAT!")
    finally:
        with flask_app.app_context():
            db.session.rollback()
            GuestSession.query.filter_by(display_name="Bot9Visitor").delete()
            if adm_new:
                u = db.session.get(User, adm_id)
                if u:
                    db.session.delete(u)
            db.session.commit()


if __name__ == "__main__":
    run_bot_test_9()
