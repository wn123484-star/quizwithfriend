import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_app
from app.services.evaluation_service import EVALUATION_CRITERIA, build_drift_evaluation, build_pair_evaluation
from app.utils.themes import AVATAR_PRESETS, resolve_avatar


def run_bot_test_3():
    flask_app = create_app(skip_bootstrap=True)
    flask_app.config["TESTING"] = True
    backend_name = flask_app.config.get("DB_BACKEND", "unknown").upper()

    assert len(AVATAR_PRESETS) >= 8
    assert all("<svg" in a["svg"] for a in AVATAR_PRESETS)
    assert resolve_avatar("sage")["id"] == "fox"
    assert resolve_avatar("rabbit")["id"] == "rabbit"

    assert len(EVALUATION_CRITERIA) >= 6

    sample_comp = {
        "my_name": "An",
        "partner_name": "Bình",
        "match_percent": 75,
        "weighted_percent": 82,
        "match_count": 15,
        "overlap_count": 20,
        "mutual_unlocked": False,
        "by_category": [
            {"category": "Ẩm thực & Gu ăn uống", "total": 5, "match": 5, "percent": 100},
            {"category": "Du lịch & Khám phá", "total": 5, "match": 2, "percent": 40},
        ],
    }
    ev_pair = build_pair_evaluation(sample_comp)
    assert ev_pair and ev_pair["headline"] and ev_pair["summary"]
    combined_pair = " ".join([ev_pair["title"], ev_pair["headline"], ev_pair["summary"], ev_pair["suggestion"], *ev_pair["highlights"]])
    assert "AI" not in combined_pair and "Groq" not in combined_pair

    sample_drift = {
        "my_name": "An",
        "partner_name": "Bình",
        "new_match_percent": 80,
        "prev_match_percent": 70,
        "delta_match": 10,
        "retake_mode": "same_deck",
        "self_consistency_me": 85,
        "self_consistency_partner": 75,
        "transition_summary": {
            "anchored_match": 10,
            "co_evolution": 2,
            "convergence": 4,
            "divergence": 1,
            "persistent_diff": 3,
            "swap_count": 1,
        },
        "radar": {
            "top_rising": {"category": "Ẩm thực", "delta": 25},
            "top_dropping": {"category": "Giải trí", "delta": -10},
        },
    }
    ev_drift = build_drift_evaluation(sample_drift)
    assert ev_drift and ev_drift["headline"] and ev_drift["summary"]
    combined_drift = " ".join([ev_drift["title"], ev_drift["headline"], ev_drift["summary"], ev_drift["suggestion"], *ev_drift["highlights"]])
    assert "AI" not in combined_drift and "Groq" not in combined_drift

    client = flask_app.test_client()
    r_home = client.get("/")
    assert r_home.status_code == 200
    home_html = r_home.get_data(as_text=True)
    assert "Góc nhìn hôm nay" in home_html

    r_fav = client.get("/favicon.ico", follow_redirects=False)
    assert r_fav.status_code in (301, 302)

    print(f"Bot Test #3 [{backend_name}]: Avatar dong vat + Danh gia 6 tieu chi (khong chua tu AI) + Trang chu & Favicon deu DAT!")


if __name__ == "__main__":
    run_bot_test_3()
