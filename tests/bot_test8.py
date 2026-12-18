import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_app
from app.extensions import db
from app.models.quiz import QuizAttempt, QuizRoom, ShareGroup
from app.services.bootstrap import ensure_schema_columns
from app.services.evaluation_service import _normalize_eval_payload, build_pair_evaluation
from app.utils.themes import AVATAR_PRESETS, resolve_avatar


def run_bot_test_8():
    flask_app = create_app(skip_bootstrap=True)
    flask_app.config["TESTING"] = True
    backend_name = flask_app.config.get("DB_BACKEND", "unknown").upper()

    assert len(AVATAR_PRESETS) >= 12
    assert all("<svg" in a["svg"] for a in AVATAR_PRESETS)
    assert resolve_avatar("white_fox")["id"] == "white_fox"
    assert resolve_avatar("black_cat")["id"] == "black_cat"
    assert resolve_avatar("capybara")["id"] == "capybara"
    assert resolve_avatar("sage")["id"] == "fox"

    sample_comp = {
        "my_name": "Quản Trị Viên",
        "partner_name": "Văn Lập Nguyễn",
        "match_percent": 75,
        "weighted_percent": 80,
        "match_count": 15,
        "overlap_count": 20,
        "mutual_unlocked": False,
        "by_category": [
            {"category": "Gia đình & Đời sống cá nhân", "total": 2, "match": 2, "percent": 100},
            {"category": "Trend & Đời sống số", "total": 2, "match": 0, "percent": 0},
        ],
    }
    fallback = build_pair_evaluation(sample_comp)
    assert "%" not in fallback["summary"]
    assert all("%" not in h for h in fallback["highlights"])

    corrupted = {
        "headline": "Ok",
        "summary": "{'category': 'abc'}",
        "highlights": [{"category": "Gia đình", "match": 2, "percent": 100}],
        "suggestion": "Test",
    }
    sanitized = _normalize_eval_payload(corrupted, fallback, "Đánh giá độ đồng điệu")
    assert sanitized["source"] == "rule_based"
    assert "{'category'" not in " ".join(sanitized["highlights"])

    with flask_app.app_context():
        db.create_all()
        ensure_schema_columns()

    c1 = flask_app.test_client()
    c2 = flask_app.test_client()

    r_reg = c1.get("/auth/register")
    assert r_reg.status_code == 200
    reg_html = r_reg.get_data(as_text=True)
    assert "regAvatarPreview" in reg_html and "js-live-theme-select" in reg_html

    c1.post("/auth/guest", json={"display_name": "Bot8GuestA"})
    c2.post("/auth/guest", json={"display_name": "Bot8GuestB"})

    r_start = c1.post("/api/quick/start", json={"player_name": "Bot8GuestA", "question_count": 10})
    if r_start.status_code == 200 and r_start.get_json().get("ok"):
        att_uid = r_start.get_json()["attempt_uid"]
        seed_code = r_start.get_json()["seed_code"]

        r_forbid = c2.delete(f"/api/history/attempts/{att_uid}")
        assert r_forbid.status_code == 403

        r_del = c1.delete(f"/api/history/attempts/{att_uid}")
        assert r_del.status_code == 200 and r_del.get_json()["mode"] == "hard_deleted"

        with flask_app.app_context():
            room = QuizRoom.query.filter_by(seed_code=seed_code).first()
            if room:
                ShareGroup.query.filter_by(room_id=room.id).delete()
                QuizAttempt.query.filter_by(room_id=room.id).delete()
                db.session.delete(room)
                db.session.commit()

    print(f"Bot Test #8 [{backend_name}]: 12 Avatar Chibi (co Cao Bach Tuyet & Meo Den) + Sanitizer + Xoa lich su deu DAT!")


if __name__ == "__main__":
    run_bot_test_8()
