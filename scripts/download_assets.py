import re
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent.parent
VENDOR_DIR = ROOT / "static" / "vendor"

ASSET_MAP = {
    "bootstrap/bootstrap.min.css": "https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css",
    "bootstrap/bootstrap.bundle.min.js": "https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js",
    "bootstrap-icons/bootstrap-icons.min.css": "https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.3/font/bootstrap-icons.min.css",
    "bootstrap-icons/fonts/bootstrap-icons.woff2": "https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.3/font/fonts/bootstrap-icons.woff2",
    "bootstrap-icons/fonts/bootstrap-icons.woff": "https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.3/font/fonts/bootstrap-icons.woff",
    "html2canvas/html2canvas.min.js": "https://cdn.jsdelivr.net/npm/html2canvas@1.4.1/dist/html2canvas.min.js",
    "chartjs/chart.umd.min.js": "https://cdn.jsdelivr.net/npm/chart.js@4.4.4/dist/chart.umd.min.js",
    "socketio/socket.io.min.js": "https://cdn.jsdelivr.net/npm/socket.io-client@4.7.5/dist/socket.io.min.js",
}

GOOGLE_FONT_CSS_URL = "https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700&display=swap"
MODERN_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"


def download_file(url, dest_path):
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    resp = requests.get(url, headers={"User-Agent": MODERN_UA}, timeout=30)
    resp.raise_for_status()
    dest_path.write_bytes(resp.content)
    print(f"[OK] {dest_path.relative_to(ROOT)}")


def download_be_vietnam_pro_font():
    font_dir = VENDOR_DIR / "fonts"
    font_dir.mkdir(parents=True, exist_ok=True)
    resp = requests.get(GOOGLE_FONT_CSS_URL, headers={"User-Agent": MODERN_UA}, timeout=30)
    resp.raise_for_status()
    css_text = resp.text
    urls = sorted(set(re.findall(r"url\((https://[^)]+)\)", css_text)))
    for idx, font_url in enumerate(urls, start=1):
        ext = ".woff2" if ".woff2" in font_url else ".ttf"
        local_name = f"be-vietnam-pro-{idx}{ext}"
        local_path = font_dir / local_name
        download_file(font_url, local_path)
        css_text = css_text.replace(font_url, f"./{local_name}")
    css_path = font_dir / "be-vietnam-pro.css"
    css_path.write_text(css_text, encoding="utf-8")
    print(f"[OK] {css_path.relative_to(ROOT)}")


def main():
    print("Dang tai cac thu vien giao dien de chay offline...")
    failed = []
    for rel_path, url in ASSET_MAP.items():
        try:
            download_file(url, VENDOR_DIR / rel_path)
        except Exception as exc:
            failed.append((rel_path, str(exc)))
            print(f"[LOI] {rel_path}: {exc}")
    try:
        download_be_vietnam_pro_font()
    except Exception as exc:
        failed.append(("fonts/be-vietnam-pro.css", str(exc)))
        print(f"[LOI] Font Be Vietnam Pro: {exc}")

    if failed:
        print(f"Hoan tat voi {len(failed)} tep bi loi mang.")
    else:
        print("Da tai day du toan bo thu vien offline thanh cong!")


if __name__ == "__main__":
    main()
