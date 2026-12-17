import json
import sys
from app import create_app
from app.services.bootstrap import bootstrap_all


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "init-all"
    flask_app = create_app(skip_bootstrap=True)
    db_backend = flask_app.config.get("DB_BACKEND", "unknown")
    db_note = flask_app.config.get("DB_STATUS_NOTE", "")
    print(f"[DB] Backend: {db_backend.upper()} - {db_note}")

    try:
        if cmd == "init-all":
            results = bootstrap_all(flask_app, force_sync_banks=False)
            print(json.dumps({"command": "init-all", "db_backend": db_backend, "banks": results}, ensure_ascii=False, indent=2))
        elif cmd == "sync-banks":
            force = "--force" in sys.argv
            results = bootstrap_all(flask_app, force_sync_banks=force)
            print(json.dumps({"command": "sync-banks", "db_backend": db_backend, "force": force, "banks": results}, ensure_ascii=False, indent=2))
        else:
            print(f"Unknown command: {cmd}")
            sys.exit(1)
    except Exception as exc:
        print(f"[LOI DB] Khong the khoi tao co so du lieu ({db_backend}): {exc}")
        sys.exit(1)


if __name__ == "__main__":
    main()
