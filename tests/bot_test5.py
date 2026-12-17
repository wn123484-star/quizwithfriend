import sys

from pathlib import Path



ROOT = Path(__file__).resolve().parent.parent

if str(ROOT) not in sys.path:

    sys.path.insert(0, str(ROOT))



from app import create_app

from app.blueprints.schedules import _parse_scheduled_datetime

from app.extensions import db

from app.models.system import AuditLog

from app.models.user import User





def _ensure_user(username, email, role):

    u = User.query.filter((User.username == username) | (User.email == email)).first()

    if u:

        u.username = username

        u.email = email

        u.role = role

        u.is_active = True

        u.set_password("Test@123456")

        db.session.commit()

        return u, False

    u = User(username=username, email=email, display_name=username, role=role, is_active=True)

    u.set_password("Test@123456")

    db.session.add(u)

    db.session.commit()

    return u, True





def run_bot_test_5():

    flask_app = create_app(skip_bootstrap=True)

    flask_app.config["TESTING"] = True

    backend_name = flask_app.config.get("DB_BACKEND", "unknown").upper()



    created_ids = []

    with flask_app.app_context():

        db.create_all()

        u_mod, m_new = _ensure_user("bottest5_mod", "bottest5_mod@local.test", "mod")

        u_adm, a_new = _ensure_user("bottest5_adm", "bottest5_adm@local.test", "admin")

        if m_new:

            created_ids.append(u_mod.id)

        if a_new:

            created_ids.append(u_adm.id)



    c_mod = flask_app.test_client()

    c_adm = flask_app.test_client()



    try:

        dt_utc = _parse_scheduled_datetime("custom", "2026-12-25T10:00")

        assert dt_utc.hour == 3 and dt_utc.day == 25



        c_mod.post("/auth/login", data={"identifier": "bottest5_mod", "password": "Test@123456"})

        assert c_mod.get("/admin/api/analytics").status_code == 200

        assert c_mod.get("/admin/api/ai/config").status_code == 403

        assert c_mod.post("/admin/api/ai/keys", json={"raw_keys": "gsk_x"}).status_code == 403



        c_adm.post("/auth/login", data={"identifier": "bottest5_adm", "password": "Test@123456"})

        assert c_adm.get("/admin/api/ai/config").status_code == 200

        assert c_adm.get("/auth/profile").status_code == 200

        assert c_adm.get("/history?tab=schedule").status_code == 200



        print(f"Bot Test #5 [{backend_name}]: RBAC Mod/Admin + UTC+7 Custom Date + Profile & History Schedule deu DAT!")

    finally:

        with flask_app.app_context():

            db.session.rollback()

            for uid in created_ids:

                AuditLog.query.filter_by(actor_user_id=uid).delete()

                u = db.session.get(User, uid)

                if u:

                    db.session.delete(u)

            db.session.commit()





if __name__ == "__main__":

    run_bot_test_5()
