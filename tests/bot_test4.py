import sys

from pathlib import Path



ROOT = Path(__file__).resolve().parent.parent

if str(ROOT) not in sys.path:

    sys.path.insert(0, str(ROOT))



from app import create_app

from app.extensions import db

from app.models.system import AIApiKey, AuditLog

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





def run_bot_test_4():

    flask_app = create_app(skip_bootstrap=True)

    flask_app.config["TESTING"] = True

    backend_name = flask_app.config.get("DB_BACKEND", "unknown").upper()



    created_user_ids = []

    created_key_ids = []



    with flask_app.app_context():

        db.create_all()

        adm, adm_new = _ensure_user("bottest4_admin", "bottest4_admin@local.test", "admin")

        usr, usr_new = _ensure_user("bottest4_user", "bottest4_user@local.test", "user")

        if adm_new:

            created_user_ids.append(adm.id)

        if usr_new:

            created_user_ids.append(usr.id)



    c_user = flask_app.test_client()

    c_admin = flask_app.test_client()



    try:

        c_user.post("/auth/login", data={"identifier": "bottest4_user", "password": "Test@123456"})

        assert c_user.get("/admin/api/analytics").status_code == 403



        c_admin.post("/auth/login", data={"identifier": "bottest4_admin", "password": "Test@123456"})

        r_dash = c_admin.get("/admin")

        assert r_dash.status_code == 200

        assert "Trung tâm Quản trị" in r_dash.get_data(as_text=True)



        r_an = c_admin.get("/admin/api/analytics")

        assert r_an.status_code == 200

        an = r_an.get_json()["analytics"]

        assert "growth" in an and "daily_activity" in an and "ai_engine" in an



        r_q = c_admin.get("/admin/api/questions?page=1&per_page=5")

        assert r_q.status_code == 200 and r_q.get_json()["ok"] is True



        r_u = c_admin.get("/admin/api/users?page=1&per_page=5")

        assert r_u.status_code == 200 and r_u.get_json()["ok"] is True



        r_cfg = c_admin.get("/admin/api/ai/config")

        assert r_cfg.status_code == 200 and len(r_cfg.get_json()["criteria"]) >= 6



        r_add_k = c_admin.post(

            "/admin/api/ai/keys",

            json={"raw_keys": "gsk_test_dummy_key_001\ngsk_test_dummy_key_002", "label": "Bot4 Key", "priority": 50},

        )

        assert r_add_k.status_code == 200 and r_add_k.get_json()["added_count"] == 2

        added_keys = r_add_k.get_json()["keys"]

        created_key_ids.extend([k["id"] for k in added_keys])



        r_tog = c_admin.post(f"/admin/api/ai/keys/{added_keys[0]['id']}/toggle")

        assert r_tog.status_code == 200 and r_tog.get_json()["key"]["is_active"] is False



        r_del = c_admin.delete(f"/admin/api/ai/keys/{added_keys[0]['id']}")

        assert r_del.status_code == 200

        created_key_ids.remove(added_keys[0]["id"])



        r_logs = c_admin.get("/admin/api/audit-logs?limit=10")

        assert r_logs.status_code == 200 and len(r_logs.get_json()["logs"]) >= 1



        print(f"Bot Test #4 [{backend_name}]: Phan quyen Admin + 6 tru cot + Quan tri cau hoi & Kho Groq Da Key deu DAT!")

    finally:

        with flask_app.app_context():

            db.session.rollback()

            for kid in created_key_ids:

                k = db.session.get(AIApiKey, kid)

                if k:

                    db.session.delete(k)

            for uid in created_user_ids:

                AuditLog.query.filter_by(actor_user_id=uid).delete()

                u = db.session.get(User, uid)

                if u:

                    db.session.delete(u)

            db.session.commit()





if __name__ == "__main__":

    run_bot_test_4()
