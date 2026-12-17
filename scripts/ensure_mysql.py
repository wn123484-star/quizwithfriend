import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

WINDOWS_MYSQL_SERVICES = ("MySQL84", "MySQL80", "MySQL57", "MySQL", "MariaDB", "mysqld")


def is_port_open(host, port, timeout=1.2):
    try:
        with socket.create_connection((str(host), int(port)), timeout=timeout):
            return True
    except OSError:
        return False


def try_start_windows_service():
    for svc in WINDOWS_MYSQL_SERVICES:
        res = subprocess.run(["sc", "query", svc], capture_output=True, text=True)
        if res.returncode == 0:
            if "RUNNING" in res.stdout:
                return True, svc
            start_res = subprocess.run(["net", "start", svc], capture_output=True, text=True)
            if start_res.returncode == 0:
                return True, svc
    return False, None


def find_local_mysqld_binaries():
    candidates = [
        Path("C:/xampp/mysql/bin/mysqld.exe"),
        Path("D:/xampp/mysql/bin/mysqld.exe"),
    ]
    for base in (Path("C:/laragon/bin/mysql"), Path("D:/laragon/bin/mysql"), Path("C:/wamp64/bin/mysql")):
        if base.exists():
            for exe in base.glob("**/bin/mysqld.exe"):
                candidates.append(exe)
    return [p for p in candidates if p.is_file()]


def main():
    db_engine = os.getenv("DB_ENGINE", "auto").strip().lower()
    if db_engine == "sqlite":
        print("[DB] Dang cau hinh chay SQLite cuc bo (DB_ENGINE=sqlite).")
        sys.exit(0)

    host = os.getenv("MYSQL_HOST", "127.0.0.1").strip()
    port = int(os.getenv("MYSQL_PORT", "3306"))

    if is_port_open(host, port):
        print(f"[OK] MySQL dang hoat dong tai {host}:{port}.")
        sys.exit(0)

    if host in ("127.0.0.1", "localhost"):
        print(f"[INFO] Chua thay MySQL chay tai {host}:{port}. Dang thu kiem tra dich vu MySQL tren may...")
        started, svc_name = try_start_windows_service()
        if started:
            for _ in range(10):
                if is_port_open(host, port):
                    print(f"[OK] Da tu dong bat dich vu {svc_name} tai {host}:{port}.")
                    sys.exit(0)
                time.sleep(0.5)

        bins = find_local_mysqld_binaries()
        if bins:
            print(f"[GOI Y] Phat hien MySQL tai: {bins[0]}")
            print("        Hay mo XAMPP/Laragon va bam Start MySQL neu muon dung MySQL ngay.")
        else:
            print("[GOI Y] May chua bat hoac chua cai MySQL (XAMPP / Laragon / MySQL Server).")

    allow_fb = os.getenv("ALLOW_SQLITE_FALLBACK", "true").strip().lower() in ("1", "true", "yes", "on")
    if allow_fb:
        print("[OK] Che do phat trien tu dong dung SQLite cuc bo (instance/dongdieu_dev.sqlite3).")
        print("     Khi nao ban bat MySQL (cong 3306), web se tu dong chuyen lai sang MySQL ngay.")
        sys.exit(0)

    print("[LOI] ALLOW_SQLITE_FALLBACK=false va MySQL chua chay.")
    sys.exit(1)


if __name__ == "__main__":
    main()
