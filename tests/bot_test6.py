import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_app


def run_bot_test_6():
    flask_app = create_app(skip_bootstrap=True)
    flask_app.config["TESTING"] = True
    backend_name = flask_app.config.get("DB_BACKEND", "unknown").upper()

    client = flask_app.test_client()

    r_404_html = client.get("/duong-dan-khong-ton-tai-xyz")
    assert r_404_html.status_code == 404
    html_body = r_404_html.get_data(as_text=True)
    assert "404" in html_body
    assert "Tải lại trang" in html_body
    assert "Về trang chủ" in html_body

    r_404_api = client.get("/api/khong-ton-tai-xyz")
    assert r_404_api.status_code == 404
    api_json = r_404_api.get_json()
    assert api_json["ok"] is False and api_json["code"] == 404

    quiz_play_js = (ROOT / "static" / "js" / "quiz_play.js").read_text(encoding="utf-8")
    assert "trên máy chủ" not in quiz_play_js
    assert "trên hệ thống" not in quiz_play_js
    assert "Đã lưu" in quiz_play_js

    print(f"Bot Test #6 [{backend_name}]: Trang loi toan man hinh + API JSON error + nhan Da luu gon gang deu DAT!")


if __name__ == "__main__":
    run_bot_test_6()
