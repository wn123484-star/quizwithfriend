import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_app
from app.extensions import db
from app.models.bank import Category, Question, QuestionOption
from app.models.quiz import AttemptAnswer, ComparisonConsent, QuizAttempt, QuizRoom, ShareGroup
from app.models.system import Notification
from app.models.user import GuestSession, User
from app.utils.crypto import sha256_text


def ensure_min_questions():
    active_count = Question.query.filter_by(is_active=True).count()
    created_q_ids = []
    created_cat_id = None
    if active_count >= 10:
        return created_q_ids, created_cat_id

    cat = Category.query.filter_by(slug="bot-test-sample").first()
    if not cat:
        cat = Category(name="Kiểm thử Bot", slug="bot-test-sample", weight=1.0, display_order=999)
        db.session.add(cat)
        db.session.flush()
        created_cat_id = cat.id

    for i in range(1, 13):
        uid = f"bottest1:{i}"
        if Question.query.filter_by(external_uid=uid).first():
            continue
        q_text = f"Câu hỏi kiểm thử tự động số {i}?"
        q = Question(
            pack_code="bottest1",
            source_id=str(i),
            external_uid=uid,
            category_id=cat.id,
            question_text=q_text,
            question_hash=sha256_text(q_text.lower()),
            is_active=True,
        )
        for opt_i in range(4):
            q.options.append(QuestionOption(option_index=opt_i, option_text=f"Phương án {opt_i + 1}"))
        db.session.add(q)
        db.session.flush()
        created_q_ids.append(q.id)
    db.session.commit()
    return created_q_ids, created_cat_id


def run_bot_test_1():
    flask_app = create_app(skip_bootstrap=True)
    flask_app.config["TESTING"] = True
    backend_name = flask_app.config.get("DB_BACKEND", "unknown").upper()

    created_q_ids = []
    created_cat_id = None
    created_room_ids = []
    created_guest_ids = []
    created_user_ids = []

    with flask_app.app_context():
        db.create_all()
        created_q_ids, created_cat_id = ensure_min_questions()

    client_a = flask_app.test_client()
    client_b = flask_app.test_client()

    try:
        r_health = client_a.get("/api/health")
        assert r_health.status_code == 200, f"Health failed: {r_health.status_code}"
        health_data = r_health.get_json()
        assert health_data["status"] == "ok"
        assert health_data["active_questions"] >= 10

        r_home = client_a.get("/")
        assert r_home.status_code == 200

        r_guest_a = client_a.post("/auth/guest", json={"display_name": "BotAlpha"})
        assert r_guest_a.status_code == 200 and r_guest_a.get_json()["ok"] is True

        r_start_a = client_a.post(
            "/api/quick/start",
            json={"player_name": "BotAlpha", "question_count": 10, "auto_advance": True},
        )
        assert r_start_a.status_code == 200
        start_a = r_start_a.get_json()
        assert start_a["ok"] is True
        attempt_a_uid = start_a["attempt_uid"]
        group_code = start_a["group_code"]
        seed_code = start_a["seed_code"]

        with flask_app.app_context():
            room = QuizRoom.query.filter_by(seed_code=seed_code).first()
            assert room is not None
            created_room_ids.append(room.id)
            q_ids = json.loads(room.question_ids_json)
            assert len(q_ids) == 10

            att_a = QuizAttempt.query.filter_by(attempt_uid=attempt_a_uid).first()
            if att_a.guest_session_id:
                created_guest_ids.append(att_a.guest_session_id)

        r_play_a = client_a.get(f"/quiz/{attempt_a_uid}")
        assert r_play_a.status_code == 200

        for idx, qid in enumerate(q_ids):
            r_ans = client_a.post(
                f"/api/attempts/{attempt_a_uid}/answer",
                json={"question_id": qid, "option_index": idx % 4, "current_index": idx},
            )
            assert r_ans.status_code == 200 and r_ans.get_json()["ok"] is True

        r_done_a = client_a.post(f"/api/attempts/{attempt_a_uid}/complete")
        assert r_done_a.status_code == 200 and r_done_a.get_json()["ok"] is True

        r_invite = client_b.get(f"/g/{group_code}")
        assert r_invite.status_code == 200

        r_start_b = client_b.post(
            "/api/quick/start",
            json={"player_name": "BotBeta", "group_code": group_code},
        )
        assert r_start_b.status_code == 200
        start_b = r_start_b.get_json()
        attempt_b_uid = start_b["attempt_uid"]

        with flask_app.app_context():
            att_b = QuizAttempt.query.filter_by(attempt_uid=attempt_b_uid).first()
            if att_b.guest_session_id:
                created_guest_ids.append(att_b.guest_session_id)

        for idx, qid in enumerate(q_ids):
            choice = (idx % 4) if idx < 7 else ((idx + 1) % 4)
            r_ans = client_b.post(
                f"/api/attempts/{attempt_b_uid}/answer",
                json={"question_id": qid, "option_index": choice, "current_index": idx},
            )
            assert r_ans.status_code == 200

        r_done_b = client_b.post(f"/api/attempts/{attempt_b_uid}/complete")
        assert r_done_b.status_code == 200 and r_done_b.get_json()["ok"] is True

        r_cmp_locked = client_a.get(f"/api/attempts/{attempt_a_uid}/compare/{attempt_b_uid}")
        assert r_cmp_locked.status_code == 200
        cmp_locked = r_cmp_locked.get_json()["comparison"]
        assert cmp_locked["match_percent"] == 70
        assert cmp_locked["mutual_unlocked"] is False
        assert cmp_locked["consent_state"] == "NONE"
        assert cmp_locked["details"][0]["partner_choice"] is None

        r_c1 = client_a.post(f"/api/attempts/{attempt_a_uid}/consent/{attempt_b_uid}", json={"allow_detail": True})
        assert r_c1.status_code == 200
        c1 = r_c1.get_json()["comparison"]
        assert c1["mutual_unlocked"] is False
        assert c1["consent_state"] == "ME_ONLY"
        assert c1["details"][0]["partner_choice"] is None

        r_c2 = client_b.post(f"/api/attempts/{attempt_b_uid}/consent/{attempt_a_uid}", json={"allow_detail": True})
        assert r_c2.status_code == 200
        c2 = r_c2.get_json()["comparison"]
        assert c2["mutual_unlocked"] is True
        assert c2["consent_state"] == "MUTUAL_UNLOCKED"
        assert c2["details"][0]["partner_choice"] is not None

        r_stats = client_a.get(f"/api/groups/{group_code}/stats?attempt_uid={attempt_a_uid}")
        assert r_stats.status_code == 200
        st_data = r_stats.get_json()
        assert st_data["group_stats"]["completed_count"] == 2
        assert len(st_data["group_stats"]["pairwise"]) == 1
        assert st_data["community_stats"]["room_total_completed"] >= 2

        r_res_page = client_a.get(f"/result/{attempt_a_uid}")
        assert r_res_page.status_code == 200

        r_notif = client_a.get("/api/notifications")
        assert r_notif.status_code == 200
        assert r_notif.get_json()["unread_count"] >= 1

        print(f"Bot Test #1 [{backend_name}]: Tat ca 14 buoc kiem thu deu DAT!")
    finally:
        with flask_app.app_context():
            for rid in created_room_ids:
                ComparisonConsent.query.filter_by(room_id=rid).delete()
                att_ids = [r[0] for r in QuizAttempt.query.with_entities(QuizAttempt.id).filter_by(room_id=rid).all()]
                if att_ids:
                    AttemptAnswer.query.filter(AttemptAnswer.attempt_id.in_(att_ids)).delete(synchronize_session=False)
                QuizAttempt.query.filter_by(room_id=rid).delete()
                ShareGroup.query.filter_by(room_id=rid).delete()
                room = db.session.get(QuizRoom, rid)
                if room:
                    db.session.delete(room)
            for gid in set(created_guest_ids):
                Notification.query.filter_by(guest_session_id=gid).delete()
                guest = db.session.get(GuestSession, gid)
                if guest:
                    db.session.delete(guest)
            for uid in set(created_user_ids):
                user = db.session.get(User, uid)
                if user:
                    db.session.delete(user)
            for qid in created_q_ids:
                q = db.session.get(Question, qid)
                if q:
                    db.session.delete(q)
            if created_cat_id:
                cat = db.session.get(Category, created_cat_id)
                if cat:
                    db.session.delete(cat)
            db.session.commit()


if __name__ == "__main__":
    run_bot_test_1()
