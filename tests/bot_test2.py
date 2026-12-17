import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_app
from app.extensions import db
from app.models.bank import Category, Question, QuestionOption
from app.models.live import LiveRoom, LiveRoomDeck, LiveRoomMember
from app.models.quiz import AttemptAnswer, ComparisonConsent, QuizAttempt, QuizRoom, ShareGroup
from app.models.schedule import RetakeSchedule
from app.models.system import AuditLog, Notification
from app.models.user import User
from app.utils.crypto import sha256_text


def _ensure_questions():
    active_count = Question.query.filter_by(is_active=True).count()
    created_q = []
    created_cat = None
    if active_count >= 24:
        return created_q, created_cat
    cat = Category.query.filter_by(slug="bot-test-2-cat").first()
    if not cat:
        cat = Category(name="Kiểm thử Bot 2", slug="bot-test-2-cat", weight=1.0, display_order=998)
        db.session.add(cat)
        db.session.flush()
        created_cat = cat.id
    for i in range(1, 26):
        uid = f"bottest2:{i}"
        if Question.query.filter_by(external_uid=uid).first():
            continue
        q_text = f"Câu hỏi kiểm thử Bot 2 số {i}?"
        q = Question(
            pack_code="bottest2",
            source_id=str(i),
            external_uid=uid,
            category_id=cat.id,
            question_text=q_text,
            question_hash=sha256_text(q_text.lower()),
            is_active=True,
        )
        for oi in range(4):
            q.options.append(QuestionOption(option_index=oi, option_text=f"Lựa chọn {oi + 1}"))
        db.session.add(q)
        db.session.flush()
        created_q.append(q.id)
    db.session.commit()
    return created_q, created_cat


def _create_test_user(username, email, display_name):
    u = User.query.filter_by(username=username).first()
    if u:
        return u
    u = User(username=username, email=email, display_name=display_name, role="user", is_active=True)
    u.set_password("Test@123456")
    db.session.add(u)
    db.session.commit()
    return u


def _login_client(client, username):
    res = client.post(
        "/auth/login",
        data={"identifier": username, "password": "Test@123456", "remember": "on"},
        follow_redirects=False,
    )
    assert res.status_code in (302, 200)


def run_bot_test_2():
    flask_app = create_app(skip_bootstrap=True)
    flask_app.config["TESTING"] = True
    backend_name = flask_app.config.get("DB_BACKEND", "unknown").upper()

    created_q = []
    created_cat = None
    created_live_room_ids = []
    created_room_ids = []
    created_schedule_ids = []
    created_user_ids = []

    with flask_app.app_context():
        db.create_all()
        created_q, created_cat = _ensure_questions()
        u_a = _create_test_user("bottest2_alpha", "bottest2_alpha@local.test", "BotTwo Alpha")
        u_b = _create_test_user("bottest2_beta", "bottest2_beta@local.test", "BotTwo Beta")
        created_user_ids.extend([u_a.id, u_b.id])

    client_a = flask_app.test_client()
    client_b = flask_app.test_client()

    try:
        _login_client(client_a, "bottest2_alpha")
        _login_client(client_b, "bottest2_beta")

        r_create = client_a.post("/api/live/create", json={"title": "Phòng Bot 2", "display_name": "BotTwo Alpha"})
        assert r_create.status_code == 200 and r_create.get_json()["ok"] is True
        room_code = r_create.get_json()["room_code"]

        with flask_app.app_context():
            lr = LiveRoom.query.filter_by(room_code=room_code).first()
            assert lr is not None
            created_live_room_ids.append(lr.id)

        r_join = client_b.post("/api/live/join", json={"room_code": room_code, "display_name": "BotTwo Beta"})
        assert r_join.status_code == 200 and r_join.get_json()["ok"] is True

        r_d1 = client_a.post(f"/api/live/{room_code}/decks", json={"question_count": 10})
        assert r_d1.status_code == 200 and r_d1.get_json()["ok"] is True
        r_d2 = client_b.post(f"/api/live/{room_code}/decks", json={"question_count": 10})
        assert r_d2.status_code == 200 and r_d2.get_json()["ok"] is True

        r_r1 = client_a.post(f"/api/live/{room_code}/ready", json={"is_ready": True})
        assert r_r1.status_code == 200 and r_r1.get_json()["state"]["status"] == "LOBBY"

        r_r2 = client_b.post(f"/api/live/{room_code}/ready", json={"is_ready": True})
        assert r_r2.status_code == 200 and r_r2.get_json()["state"]["status"] == "IN_ROUND"

        r_ea1 = client_a.post(f"/api/live/{room_code}/enter-round")
        r_eb1 = client_b.post(f"/api/live/{room_code}/enter-round")
        att_a1_uid = r_ea1.get_json()["attempt_uid"]
        att_b1_uid = r_eb1.get_json()["attempt_uid"]

        with flask_app.app_context():
            lr = LiveRoom.query.filter_by(room_code=room_code).first()
            for d in lr.decks:
                created_room_ids.append(d.room_id)
            round1_room = lr.decks[0].quiz_room
            round1_seed = round1_room.seed_code
            r1_qids = json.loads(round1_room.question_ids_json)
            round2_qids = json.loads(lr.decks[1].quiz_room.question_ids_json)

        a1_choices = [0, 0, 0, 0, 0, 0, 1, 1, 2, 3]
        b1_choices = [0, 0, 0, 0, 1, 1, 2, 2, 3, 2]

        for idx, qid in enumerate(r1_qids):
            assert client_a.post(f"/api/attempts/{att_a1_uid}/answer", json={"question_id": qid, "option_index": a1_choices[idx], "current_index": idx}).status_code == 200
            assert client_b.post(f"/api/attempts/{att_b1_uid}/answer", json={"question_id": qid, "option_index": b1_choices[idx], "current_index": idx}).status_code == 200

        assert client_a.post(f"/api/attempts/{att_a1_uid}/complete").status_code == 200
        assert client_b.post(f"/api/attempts/{att_b1_uid}/complete").status_code == 200

        st_after_r1 = client_a.get(f"/api/live/{room_code}/state").get_json()["state"]
        assert st_after_r1["status"] == "INTERMISSION"
        assert st_after_r1["intermission"]["deck_order"] == 1

        assert client_a.post(f"/api/live/{room_code}/ready", json={"is_ready": True}).status_code == 200
        st_r2 = client_b.post(f"/api/live/{room_code}/ready", json={"is_ready": True}).get_json()["state"]
        assert st_r2["status"] == "IN_ROUND" and st_r2["current_deck_order"] == 2

        att_a2_uid = client_a.post(f"/api/live/{room_code}/enter-round").get_json()["attempt_uid"]
        att_b2_uid = client_b.post(f"/api/live/{room_code}/enter-round").get_json()["attempt_uid"]
        for idx, qid in enumerate(round2_qids):
            assert client_a.post(f"/api/attempts/{att_a2_uid}/answer", json={"question_id": qid, "option_index": idx % 4, "current_index": idx}).status_code == 200
            assert client_b.post(f"/api/attempts/{att_b2_uid}/answer", json={"question_id": qid, "option_index": idx % 4, "current_index": idx}).status_code == 200
        assert client_a.post(f"/api/attempts/{att_a2_uid}/complete").status_code == 200
        assert client_b.post(f"/api/attempts/{att_b2_uid}/complete").status_code == 200

        fin_state = client_a.post(f"/api/live/{room_code}/finish").get_json()["state"]
        assert fin_state["status"] == "FINISHED"
        assert fin_state["grand_summary"]["completed_rounds"] == 2
        assert fin_state["grand_summary"]["total_questions_played"] == 20

        r_sc1 = client_a.post(
            "/api/schedules/create",
            json={
                "partner_identifier": "bottest2_beta",
                "retake_mode": "same_deck",
                "origin_seed_code": round1_seed,
                "parent_attempt_a_uid": att_a1_uid,
                "parent_attempt_b_uid": att_b1_uid,
                "preset": "now",
                "note": "Kiểm thử ma trận 5 trạng thái",
            },
        )
        assert r_sc1.status_code == 200 and r_sc1.get_json()["ok"] is True
        sc1_uid = r_sc1.get_json()["schedule_uid"]

        with flask_app.app_context():
            sc1 = RetakeSchedule.query.filter_by(schedule_uid=sc1_uid).first()
            created_schedule_ids.append(sc1.id)

        r_acc = client_b.post(f"/api/schedules/{sc1_uid}/respond", json={"decision": "accept"})
        assert r_acc.status_code == 200 and r_acc.get_json()["card"]["status"] == "open"

        sc_att_a = client_a.post(f"/api/schedules/{sc1_uid}/enter").get_json()["attempt_uid"]
        sc_att_b = client_b.post(f"/api/schedules/{sc1_uid}/enter").get_json()["attempt_uid"]

        a2_choices = [0, 0, 2, 1, 1, 0, 2, 0, 3, 2]
        b2_choices = [0, 0, 2, 3, 1, 0, 1, 3, 2, 3]

        for idx, qid in enumerate(r1_qids):
            assert client_a.post(f"/api/attempts/{sc_att_a}/answer", json={"question_id": qid, "option_index": a2_choices[idx], "current_index": idx}).status_code == 200
            assert client_b.post(f"/api/attempts/{sc_att_b}/answer", json={"question_id": qid, "option_index": b2_choices[idx], "current_index": idx}).status_code == 200

        assert client_a.post(f"/api/attempts/{sc_att_a}/complete").status_code == 200
        assert client_b.post(f"/api/attempts/{sc_att_b}/complete").status_code == 200

        r_drift = client_a.get(f"/api/schedules/{sc1_uid}/drift")
        assert r_drift.status_code == 200
        drift = r_drift.get_json()["drift"]
        ts = drift["transition_summary"]
        assert ts["anchored_match"] == 2
        assert ts["co_evolution"] == 1
        assert ts["divergence"] == 1
        assert ts["convergence"] == 2
        assert ts["persistent_diff"] == 4
        assert ts["swap_count"] == 3
        assert drift["comparison"]["mutual_unlocked"] is False
        assert drift["transition_items"][0]["partner_new_letter"] is None

        assert client_a.post(f"/api/attempts/{sc_att_a}/consent/{sc_att_b}", json={"allow_detail": True}).status_code == 200
        assert client_b.post(f"/api/attempts/{sc_att_b}/consent/{sc_att_a}", json={"allow_detail": True}).status_code == 200

        drift_unlocked = client_a.get(f"/api/schedules/{sc1_uid}/drift").get_json()["drift"]
        assert drift_unlocked["comparison"]["mutual_unlocked"] is True
        assert drift_unlocked["transition_items"][0]["partner_new_letter"] is not None

        r_sc2 = client_a.post(
            "/api/schedules/create",
            json={
                "partner_identifier": "bottest2_beta",
                "retake_mode": "new_deck",
                "origin_seed_code": round1_seed,
                "question_count": 10,
                "preset": "now",
                "note": "Kiểm thử chế độ mã đề mới",
            },
        )
        assert r_sc2.status_code == 200
        sc2_uid = r_sc2.get_json()["schedule_uid"]
        with flask_app.app_context():
            sc2 = RetakeSchedule.query.filter_by(schedule_uid=sc2_uid).first()
            created_schedule_ids.append(sc2.id)
            assert sc2.target_room_id != sc2.origin_room_id
            created_room_ids.append(sc2.target_room_id)
            sc2_qids = json.loads(db.session.get(QuizRoom, sc2.target_room_id).question_ids_json)

        assert client_b.post(f"/api/schedules/{sc2_uid}/respond", json={"decision": "accept"}).status_code == 200
        sc2_att_a = client_a.post(f"/api/schedules/{sc2_uid}/enter").get_json()["attempt_uid"]
        sc2_att_b = client_b.post(f"/api/schedules/{sc2_uid}/enter").get_json()["attempt_uid"]
        for idx, qid in enumerate(sc2_qids):
            assert client_a.post(f"/api/attempts/{sc2_att_a}/answer", json={"question_id": qid, "option_index": idx % 4, "current_index": idx}).status_code == 200
            assert client_b.post(f"/api/attempts/{sc2_att_b}/answer", json={"question_id": qid, "option_index": idx % 4, "current_index": idx}).status_code == 200
        assert client_a.post(f"/api/attempts/{sc2_att_a}/complete").status_code == 200
        assert client_b.post(f"/api/attempts/{sc2_att_b}/complete").status_code == 200

        drift2 = client_a.get(f"/api/schedules/{sc2_uid}/drift").get_json()["drift"]
        assert drift2["new_match_percent"] == 100
        assert len(drift2["timeline"]) >= 3

        assert client_a.get("/schedules").status_code == 200
        assert client_a.get(f"/schedules/{sc1_uid}").status_code == 200

        print(f"Bot Test #2 [{backend_name}]: Phong Cung Lam 2 vong + Lich Hen 2 che do + Ma tran 5 trang thai & Swap deu DAT!")
    finally:
        with flask_app.app_context():
            for sid in created_schedule_ids:
                sc = db.session.get(RetakeSchedule, sid)
                if sc:
                    db.session.delete(sc)
            for lrid in created_live_room_ids:
                LiveRoomDeck.query.filter_by(live_room_id=lrid).delete()
                LiveRoomMember.query.filter_by(live_room_id=lrid).delete()
                lr = db.session.get(LiveRoom, lrid)
                if lr:
                    db.session.delete(lr)
            for rid in set(created_room_ids):
                ComparisonConsent.query.filter_by(room_id=rid).delete()
                att_ids = [r[0] for r in QuizAttempt.query.with_entities(QuizAttempt.id).filter_by(room_id=rid).all()]
                if att_ids:
                    AttemptAnswer.query.filter(AttemptAnswer.attempt_id.in_(att_ids)).delete(synchronize_session=False)
                QuizAttempt.query.filter_by(room_id=rid).delete()
                ShareGroup.query.filter_by(room_id=rid).delete()
                room = db.session.get(QuizRoom, rid)
                if room:
                    db.session.delete(room)
            for uid in set(created_user_ids):
                Notification.query.filter_by(user_id=uid).delete()
                AuditLog.query.filter_by(actor_user_id=uid).delete()
                user = db.session.get(User, uid)
                if user:
                    db.session.delete(user)
            for qid in created_q:
                q = db.session.get(Question, qid)
                if q:
                    db.session.delete(q)
            if created_cat:
                cat = db.session.get(Category, created_cat)
                if cat:
                    db.session.delete(cat)
            db.session.commit()


if __name__ == "__main__":
    run_bot_test_2()
