import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAX_BOTS = 30


def find_bot_script(index):
    candidates = [
        ROOT / "tests" / f"bot_test{index}.py",
        ROOT / f"bot_test{index}.py",
    ]
    for path in candidates:
        if path.is_file():
            return path
    return None


def main():
    requested = []
    if len(sys.argv) > 1:
        for arg in sys.argv[1:]:
            if arg.isdigit():
                requested.append(int(arg))
    indices = requested if requested else list(range(1, MAX_BOTS + 1))

    found = []
    for idx in indices:
        script_path = find_bot_script(idx)
        if script_path is not None:
            found.append((idx, script_path))

    if not found:
        print("[BOT_TEST] Chua co tep bot_test1..30 nao de chay. Bo qua.")
        sys.exit(0)

    print("============================================================")
    print(f"  DONG DIEU - HE THONG BOT KIEM THU TU DONG ({len(found)}/{MAX_BOTS} bot)")
    print("============================================================")

    passed = 0
    failed = 0

    for idx, script_path in found:
        rel = script_path.relative_to(ROOT)
        print(f"\n[RUN] Bot #{idx}: {rel}")
        t0 = time.perf_counter()
        proc = subprocess.run([sys.executable, str(script_path)], cwd=str(ROOT))
        elapsed = round(time.perf_counter() - t0, 2)
        if proc.returncode == 0:
            passed += 1
            print(f"[PASS] Bot #{idx} hoan tat trong {elapsed}s")
        else:
            failed += 1
            print(f"[FAIL] Bot #{idx} that bai voi ma loi {proc.returncode} ({elapsed}s)")

    print("\n============================================================")
    print(f"  KET QUA TONG HOP: PASS={passed} | FAIL={failed}")
    print("============================================================")
    sys.exit(0 if failed == 0 else 1)


if __name__ == "__main__":
    main()
