import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_app
from app.services.groq_service import _is_chat_model_id


def run_bot_test_7():
    flask_app = create_app(skip_bootstrap=True)
    flask_app.config["TESTING"] = True
    backend_name = flask_app.config.get("DB_BACKEND", "unknown").upper()

    assert _is_chat_model_id("llama-3.3-70b-versatile") is True
    assert _is_chat_model_id("whisper-large-v3") is False
    assert _is_chat_model_id("playai-tts") is False
    assert _is_chat_model_id("llama-guard-3-8b") is False

    client = flask_app.test_client()
    r_unauth = client.post("/admin/api/ai/test-prompt", json={"prompt": "test"})
    assert r_unauth.status_code == 403

    print(f"Bot Test #7 [{backend_name}]: Loc mo hinh chat Groq + bao ve endpoint test-prompt deu DAT!")


if __name__ == "__main__":
    run_bot_test_7()
