import concurrent.futures
import html
import json
import random
import re
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

import requests

BOT_ROSTER = [
    {
        "key": "kanji",
        "name": "Kanji · 寛治",
        "username": "bot_kanji_01",
        "email": "bot_kanji_01@tanso.bot",
        "avatar": "white_fox",
        "theme": "forest",
        "style": "leader",
        "desc": "Thủ lĩnh phòng · Cáo Bạch Tuyết",
    },
    {
        "key": "yuki",
        "name": "Yuki · 雪",
        "username": "bot_yuki_02",
        "email": "bot_yuki_02@tanso.bot",
        "avatar": "rabbit",
        "theme": "sakura",
        "style": "harmony",
        "desc": "Đối tác ăn ý · Thỏ Trắng",
    },
    {
        "key": "kuro",
        "name": "Kuro · 黒",
        "username": "bot_kuro_03",
        "email": "bot_kuro_03@tanso.bot",
        "avatar": "black_cat",
        "theme": "cyber",
        "style": "contrast",
        "desc": "Góc nhìn trái chiều · Mèo Đen",
    },
    {
        "key": "ren",
        "name": "Ren · 蓮",
        "username": "bot_ren_04",
        "email": "bot_ren_04@tanso.bot",
        "avatar": "shiba",
        "theme": "sunset",
        "style": "guest_upgrade",
        "desc": "Khách vãng lai · Cún Shiba",
    },
    {
        "key": "sora",
        "name": "Sora · 空",
        "username": "bot_sora_05",
        "email": "bot_sora_05@tanso.bot",
        "avatar": "capybara",
        "theme": "ocean",
        "style": "random",
        "desc": "Thành viên nhóm · Capybara",
    },
    {
        "key": "kage",
        "name": "Kage · 影",
        "username": "bot_kage_06",
        "email": "bot_kage_06@tanso.bot",
        "avatar": "owl",
        "theme": "graphite",
        "style": "security",
        "desc": "Kiểm toán bảo mật · Cú Mèo",
    },
]

BOT_PASSWORD = "BotSquad@2026"
REPORTS_DIR = Path(__file__).resolve().parent / "reports"


class BotAgent:
    def __init__(self, profile, base_url):
        self.profile = profile
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": f"TanSoBotSquad/1.0 ({profile['key']})",
                "Origin": self.base_url,
            }
        )

    def url(self, path):
        if path.startswith("http://") or path.startswith("https://"):
            return path
        return f"{self.base_url}{path}"

    def req(self, method, path, **kwargs):
        kwargs.setdefault("timeout", 20)
        t0 = time.perf_counter()
        resp = self.session.request(method, self.url(path), **kwargs)
        ms = int((time.perf_counter() - t0) * 1000)
        return resp, ms

    def ensure_logged_in(self):
        r, _ = self.req(
            "POST",
            "/auth/login",
            data={
                "identifier": self.profile["username"],
                "password": BOT_PASSWORD,
                "remember": "on",
            },
            allow_redirects=False,
        )
        if r.status_code in (302, 303):
            self.sync_profile()
            return True

        r_reg, _ = self.req(
            "POST",
            "/auth/register",
            data={
                "display_name": self.profile["name"],
                "username": self.profile["username"],
                "email": self.profile["email"],
                "password": BOT_PASSWORD,
                "confirm_password": BOT_PASSWORD,
                "avatar_seed": self.profile["avatar"],
                "theme_id": self.profile["theme"],
            },
            allow_redirects=False,
        )
        if r_reg.status_code in (302, 303):
            return True

        r2, _ = self.req(
            "POST",
            "/auth/login",
            data={
                "identifier": self.profile["email"],
                "password": BOT_PASSWORD,
                "remember": "on",
            },
            allow_redirects=False,
        )
        return r2.status_code in (302, 303)

    def sync_profile(self):
        self.req(
            "POST",
            "/auth/profile",
            data={
                "action": "profile",
                "display_name": self.profile["name"],
                "avatar_seed": self.profile["avatar"],
                "theme_id": self.profile["theme"],
            },
            allow_redirects=False,
        )

    def enter_as_guest(self):
        r, _ = self.req(
            "POST",
            "/auth/guest",
            json={"display_name": self.profile["name"], "theme_id": self.profile["theme"]},
        )
        return r.status_code == 200 and r.json().get("ok") is True

    def fetch_quiz_boot(self, attempt_uid):
        r, _ = self.req("GET", f"/quiz/{attempt_uid}")
        if r.status_code != 200:
            return None
        m = re.search(r"window\.DD_QUIZ_BOOT\s*=\s*(\{.*?\});", r.text, re.DOTALL)
        if not m:
            return None
        return json.loads(m.group(1))

    def play_attempt(self, attempt_uid, delay_range=(0.05, 0.15)):
        boot = self.fetch_quiz_boot(attempt_uid)
        if not boot:
            return False, "Không đọc được DD_QUIZ_BOOT từ trang làm bài."
        questions = boot.get("questions") or []
        style = self.profile["style"]
        for idx, q in enumerate(questions):
            opts_len = max(1, len(q.get("options") or []))
            if style == "leader":
                choice = idx % opts_len
            elif style == "harmony":
                choice = (idx % opts_len) if idx % 6 != 0 else ((idx + 1) % opts_len)
            elif style == "contrast":
                choice = (idx + 2) % opts_len
            else:
                choice = random.randrange(opts_len)

            r_ans, _ = self.req(
                "POST",
                f"/api/attempts/{attempt_uid}/answer",
                json={"question_id": q["id"], "option_index": choice, "current_index": idx},
            )
            if r_ans.status_code != 200:
                return False, f"Lỗi lưu câu {idx + 1}: HTTP {r_ans.status_code}"
            if delay_range[1] > 0:
                time.sleep(random.uniform(delay_range[0], delay_range[1]))

        r_done, _ = self.req("POST", f"/api/attempts/{attempt_uid}/complete")
        if r_done.status_code != 200 or not r_done.json().get("ok"):
            return False, f"Lỗi hoàn tất bài: HTTP {r_done.status_code}"
        return True, r_done.json().get("result_url", "")


def write_html_report(base_url, mode_title, steps):
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = REPORTS_DIR / f"report_{ts}.html"

    passed = sum(1 for s in steps if s["ok"])
    failed = len(steps) - passed
    avg_ms = int(statistics.mean([s["ms"] for s in steps])) if steps else 0

    rows_html = "\n".join(
        f"""
        <tr>
          <td><strong>{html.escape(s['bot'])}</strong></td>
          <td>{html.escape(s['step'])}</td>
          <td><span class="badge {'ok' if s['ok'] else 'fail'}">{'PASS' if s['ok'] else 'FAIL'}</span></td>
          <td>{s['ms']} ms</td>
          <td class="detail">{html.escape(s['detail'])}</td>
        </tr>
        """
        for s in steps
    )

    doc = f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Báo cáo Biệt đội Bot Tần Số — {ts}</title>
  <style>
    body {{ font-family: system-ui, -apple-system, sans-serif; background: #0f172a; color: #e2e8f0; margin: 0; padding: 28px; }}
    .wrap {{ max-width: 1080px; margin: 0 auto; }}
    .card {{ background: #1e293b; border: 1px solid #334155; border-radius: 16px; padding: 22px; margin-bottom: 18px; }}
    .kpis {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-top: 14px; }}
    .kpi {{ background: #0f172a; border: 1px solid #334155; border-radius: 12px; padding: 14px; }}
    .kpi .v {{ font-size: 1.6rem; font-weight: 700; color: #38bdf8; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 0.9rem; }}
    th, td {{ text-align: left; padding: 10px 12px; border-bottom: 1px solid #334155; }}
    th {{ color: #94a3b8; font-size: 0.78rem; text-transform: uppercase; }}
    .badge {{ padding: 3px 10px; border-radius: 999px; font-weight: 700; font-size: 0.74rem; }}
    .badge.ok {{ background: rgba(34,197,94,.2); color: #4ade80; }}
    .badge.fail {{ background: rgba(239,68,68,.2); color: #f87171; }}
    .detail {{ color: #cbd5e1; font-size: 0.84rem; }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="card">
      <h1 style="margin:0 0 6px;">Biệt đội Bot Tần Số · {html.escape(mode_title)}</h1>
      <div style="color:#94a3b8;font-size:0.9rem;">Server mục tiêu: <strong>{html.escape(base_url)}</strong> · Thời điểm: {datetime.now().strftime('%H:%M:%S %d/%m/%Y')}</div>
      <div class="kpis">
        <div class="kpi"><div>Tổng bước</div><div class="v">{len(steps)}</div></div>
        <div class="kpi"><div>Đạt (PASS)</div><div class="v" style="color:#4ade80;">{passed}</div></div>
        <div class="kpi"><div>Lỗi (FAIL)</div><div class="v" style="color:#f87171;">{failed}</div></div>
        <div class="kpi"><div>Độ trễ TB</div><div class="v">{avg_ms} ms</div></div>
      </div>
    </div>
    <div class="card">
      <table>
        <thead><tr><th>Bot</th><th>Hạng mục kiểm thử</th><th>Kết quả</th><th>Thời gian</th><th>Chi tiết</th></tr></thead>
        <tbody>{rows_html}</tbody>
      </table>
    </div>
  </div>
</body>
</html>
"""
    out_path.write_text(doc, encoding="utf-8")
    return out_path


def run_full_e2e_audit(base_url):
    print(f"\n[E2E AUDIT] Bắt đầu kiểm thử toàn diện trên: {base_url}\n")
    steps = []

    def record(bot_name, step_name, ok, ms, detail=""):
        steps.append({"bot": bot_name, "step": step_name, "ok": ok, "ms": ms, "detail": detail})
        tag = "PASS" if ok else "FAIL"
        print(f"  [{tag}] {bot_name:<14} | {step_name:<36} | {ms:>4}ms | {detail}")

    bots = {p["key"]: BotAgent(p, base_url) for p in BOT_ROSTER}
    kanji, yuki, kuro, ren, sora, kage = (
        bots["kanji"],
        bots["yuki"],
        bots["kuro"],
        bots["ren"],
        bots["sora"],
        bots["kage"],
    )

    # 1. Health & 404
    try:
        r, ms = kanji.req("GET", "/api/health")
        ok = r.status_code == 200 and r.json().get("status") == "ok"
        record(kanji.profile["name"], "Kiểm tra /api/health", ok, ms, f"HTTP {r.status_code}")
    except Exception as exc:
        record(kanji.profile["name"], "Kết nối máy chủ", False, 0, str(exc))
        return steps

    r404, ms = kage.req("GET", "/duong-dan-test-404-khong-ton-tai")
    record(kage.profile["name"], "Trang lỗi 404 toàn màn hình", r404.status_code == 404 and "404" in r404.text, ms, f"HTTP {r404.status_code}")

    # 2. Dang ky / Dang nhap + Avatar
    for b in (kanji, yuki, kuro, sora, kage):
        t0 = time.perf_counter()
        ok = b.ensure_logged_in()
        ms = int((time.perf_counter() - t0) * 1000)
        record(b.profile["name"], f"Đăng nhập & Avatar ({b.profile['avatar']})", ok, ms, b.profile["username"])

    # 3. Guest session cho Ren
    t0 = time.perf_counter()
    ok_g = ren.enter_as_guest()
    record(ren.profile["name"], "Vào chế độ Khách vãng lai", ok_g, int((time.perf_counter() - t0) * 1000), "Guest cookie")

    # 4. Gui nhanh: Kanji tao -> Yuki & Kuro cung lam -> Mo khoa 2 chieu
    r_qs, ms = kanji.req("POST", "/api/quick/start", json={"player_name": kanji.profile["name"], "question_count": 10})
    qs_ok = r_qs.status_code == 200 and r_qs.json().get("ok") is True
    record(kanji.profile["name"], "Tạo bộ Gửi nhanh 10 câu", qs_ok, ms, r_qs.json().get("group_code", "") if qs_ok else f"HTTP {r_qs.status_code}")

    if qs_ok:
        att_k = r_qs.json()["attempt_uid"]
        group_code = r_qs.json()["group_code"]

        t0 = time.perf_counter()
        ok_p, msg_p = kanji.play_attempt(att_k, delay_range=(0.0, 0.02))
        record(kanji.profile["name"], "Hoàn tất bộ Gửi nhanh", ok_p, int((time.perf_counter() - t0) * 1000), msg_p)

        r_qy, _ = yuki.req("POST", "/api/quick/start", json={"player_name": yuki.profile["name"], "group_code": group_code})
        if r_qy.status_code == 200 and r_qy.json().get("ok"):
            att_y = r_qy.json()["attempt_uid"]
            t0 = time.perf_counter()
            ok_py, _ = yuki.play_attempt(att_y, delay_range=(0.0, 0.02))
            record(yuki.profile["name"], "Tham gia & hoàn tất chung link", ok_py, int((time.perf_counter() - t0) * 1000), group_code)

            # Mo khoa 2 chieu
            kanji.req("POST", f"/api/attempts/{att_k}/consent/{att_y}", json={"allow_detail": True})
            r_c2, ms = yuki.req("POST", f"/api/attempts/{att_y}/consent/{att_k}", json={"allow_detail": True})
            cmp_data = r_c2.json().get("comparison") if r_c2.status_code == 200 else None
            ev_text = json.dumps((cmp_data or {}).get("evaluation") or {}, ensure_ascii=False)
            clean_ev = "{'category'" not in ev_text and "Groq" not in ev_text
            record(
                yuki.profile["name"],
                "Mở khóa 2 chiều & kiểm tra Đánh giá",
                bool(cmp_data and cmp_data.get("mutual_unlocked") and clean_ev),
                ms,
                f"Đồng điệu {cmp_data.get('match_percent')}%" if cmp_data else "Lỗi",
            )

            # Kage kiem tra bao mat: co doc len nhom & xoa ho lich su
            r_spy, ms = kage.req("GET", f"/api/groups/{group_code}/stats")
            record(kage.profile["name"], "Bảo mật: chặn xem lén thống kê nhóm", r_spy.status_code == 403, ms, f"HTTP {r_spy.status_code}")

            r_del_other, ms = kage.req("DELETE", f"/api/history/attempts/{att_k}")
            record(kage.profile["name"], "Bảo mật: chặn xóa hộ lịch sử", r_del_other.status_code == 403, ms, f"HTTP {r_del_other.status_code}")

    # 5. Kage kiem tra bao mat Admin
    r_adm, ms = kage.req("GET", "/admin/api/analytics")
    record(kage.profile["name"], "Bảo mật: chặn User vào /admin/api", r_adm.status_code == 403, ms, f"HTTP {r_adm.status_code}")

    # 6. Phong cung lam: Kanji & Sora
    r_lr, ms = kanji.req("POST", "/api/live/create", json={"title": "Phòng Biệt Đội Kanji", "display_name": kanji.profile["name"]})
    lr_ok = r_lr.status_code == 200 and r_lr.json().get("ok") is True
    record(kanji.profile["name"], "Tạo Phòng cùng làm", lr_ok, ms, r_lr.json().get("room_code", "") if lr_ok else "Lỗi")
    if lr_ok:
        room_code = r_lr.json()["room_code"]
        r_j, ms = sora.req("POST", "/api/live/join", json={"room_code": room_code, "display_name": sora.profile["name"]})
        record(sora.profile["name"], "Tham gia Phòng cùng làm", r_j.status_code == 200, ms, room_code)
        kanji.req("POST", f"/api/live/{room_code}/decks", json={"question_count": 10})
        kanji.req("POST", f"/api/live/{room_code}/ready", json={"is_ready": True})
        r_rdy, ms = sora.req("POST", f"/api/live/{room_code}/ready", json={"is_ready": True})
        in_round = r_rdy.status_code == 200 and r_rdy.json().get("state", {}).get("status") == "IN_ROUND"
        record(sora.profile["name"], "Đồng thuận sẵn sàng -> IN_ROUND", in_round, ms, room_code)

    # 7. Xoa bai lam do cua Sora
    r_tmp, _ = sora.req("POST", "/api/quick/start", json={"player_name": sora.profile["name"], "question_count": 10})
    if r_tmp.status_code == 200 and r_tmp.json().get("ok"):
        tmp_uid = r_tmp.json()["attempt_uid"]
        r_del, ms = sora.req("DELETE", f"/api/history/attempts/{tmp_uid}")
        record(sora.profile["name"], "Xóa bài đang làm dở trong Lịch sử", r_del.status_code == 200, ms, r_del.json().get("mode", ""))

    report_path = write_html_report(base_url, "Kiểm thử E2E Toàn diện", steps)
    passed = sum(1 for s in steps if s["ok"])
    print(f"\n[HOÀN TẤT] PASS: {passed}/{len(steps)} | Báo cáo HTML: {report_path}\n")
    return steps


def run_coop_mode(base_url):
    print("\n[CO-OP MODE] Gọi Biệt đội Bot vào chơi cùng bạn!")
    code = input("  Nhập mã nhóm Gửi nhanh (G-XXXXXX) hoặc mã Phòng cùng làm (6 ký tự): ").strip().upper()
    if not code:
        return
    try:
        cnt = int(input("  Số lượng bot muốn gọi vào (1-4, mặc định 2): ").strip() or "2")
    except ValueError:
        cnt = 2
    cnt = max(1, min(cnt, 4))
    chosen = [BotAgent(p, base_url) for p in BOT_ROSTER[:cnt]]

    for b in chosen:
        ok = b.ensure_logged_in()
        print(f"  -> {b.profile['name']} ({b.profile['avatar']}): {'Sẵn sàng' if ok else 'Lỗi đăng nhập'}")

    if code.startswith("G-"):
        def _play_quick(bot):
            r, _ = bot.req("POST", "/api/quick/start", json={"player_name": bot.profile["name"], "group_code": code})
            if r.status_code != 200 or not r.json().get("ok"):
                print(f"  [!] {bot.profile['name']} không vào được {code}: {r.text[:100]}")
                return
            uid = r.json()["attempt_uid"]
            print(f"  [+] {bot.profile['name']} đang trả lời bộ câu hỏi...")
            ok, _ = bot.play_attempt(uid, delay_range=(0.25, 0.6))
            if ok:
                bot.req("POST", f"/api/attempts/{uid}/reveal-all", json={"reveal_all": True})
                print(f"  [OK] {bot.profile['name']} đã hoàn tất & bật sẵn mở khóa chi tiết!")

        with concurrent.futures.ThreadPoolExecutor(max_workers=cnt) as ex:
            ex.map(_play_quick, chosen)
    else:
        for b in chosen:
            r, _ = b.req("POST", "/api/live/join", json={"room_code": code, "display_name": b.profile["name"]})
            if r.status_code == 200:
                print(f"  [+] {b.profile['name']} đã vào Phòng {code}.")
                b.req("POST", f"/api/live/{code}/ready", json={"is_ready": True})
        print("  [*] Các bot đã bấm Sẵn sàng! Đang chờ vòng chơi bắt đầu (Ctrl+C để dừng)...")
        try:
            while True:
                st_r, _ = chosen[0].req("GET", f"/api/live/{code}/state")
                if st_r.status_code == 200 and st_r.json().get("state", {}).get("status") == "IN_ROUND":
                    print("  [!] Vòng chơi đã bắt đầu! Các bot đang vào làm bài...")
                    for b in chosen:
                        er, _ = b.req("POST", f"/api/live/{code}/enter-round")
                        if er.status_code == 200 and er.json().get("attempt_uid"):
                            b.play_attempt(er.json()["attempt_uid"], delay_range=(0.2, 0.45))
                            print(f"  [OK] {b.profile['name']} đã nộp bài vòng này!")
                    break
                time.sleep(2)
        except KeyboardInterrupt:
            print("\n  Đã dừng chế độ Co-op.")


def run_stress_radar(base_url):
    print(f"\n[STRESS RADAR] Đo tải đồng thời trên {base_url}")
    try:
        workers = int(input("  Số luồng đồng thời (mặc định 10): ").strip() or "10")
        rounds = int(input("  Số lượt mỗi luồng (mặc định 3): ").strip() or "3")
    except ValueError:
        workers, rounds = 10, 3

    latencies = []
    errors = 0

    def _hit(idx):
        nonlocal errors
        sess = requests.Session()
        for _ in range(rounds):
            t0 = time.perf_counter()
            try:
                r = sess.get(f"{base_url}/api/health", timeout=15)
                ms = int((time.perf_counter() - t0) * 1000)
                if r.status_code == 200:
                    latencies.append(ms)
                else:
                    errors += 1
            except Exception:
                errors += 1

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        list(ex.map(_hit, range(workers)))

    if latencies:
        latencies.sort()
        p95 = latencies[int(len(latencies) * 0.95) - 1]
        print(f"  Tổng request: {len(latencies) + errors} | Thành công: {len(latencies)} | Lỗi: {errors}")
        print(f"  Độ trễ -> Min: {latencies[0]}ms | Avg: {int(statistics.mean(latencies))}ms | P95: {p95}ms | Max: {latencies[-1]}ms\n")
    else:
        print(f"  Tất cả {errors} request đều thất bại.\n")


def main():
    print("=" * 64)
    print("  TẦN SỐ — BIỆT ĐỘI BOT ĐỘC LẬP (Kanji · Yuki · Kuro · Ren · Sora · Kage)")
    print("=" * 64)
    print("Chọn máy chủ mục tiêu:")
    print("  [1] Localhost   (http://127.0.0.1:5000)")
    print("  [2] Production  (https://quiz.castle-tech.cloud)")
    print("  [3] Nhập URL tùy chỉnh")
    choice = input("Lựa chọn (1/2/3 - mặc định 2): ").strip() or "2"
    if choice == "1":
        base_url = "http://127.0.0.1:5000"
    elif choice == "3":
        base_url = input("Nhập URL (vd https://quiz.castle-tech.cloud): ").strip().rstrip("/")
    else:
        base_url = "https://quiz.castle-tech.cloud"

    while True:
        print(f"\nMục tiêu hiện tại: {base_url}")
        print("  [1] Full E2E Live Audit (6 bot tự kiểm thử toàn diện + xuất báo cáo HTML)")
        print("  [2] Co-op Mode (Gọi bot vào chơi thật cùng mã G-XXXXXX hoặc Phòng cùng làm của bạn)")
        print("  [3] Stress & Latency Radar (Đo tải & độ trễ server)")
        print("  [0] Thoát")
        mode = input("Chọn chế độ: ").strip()
        if mode == "1":
            run_full_e2e_audit(base_url)
        elif mode == "2":
            run_coop_mode(base_url)
        elif mode == "3":
            run_stress_radar(base_url)
        elif mode == "0":
            break


if __name__ == "__main__":
    main()
