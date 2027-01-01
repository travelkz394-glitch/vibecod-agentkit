import argparse
import os
import sys
import uvicorn
from .store import Store, backup_database, restore_database, export_json_file


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in {"migrate", "backup", "restore", "export", "version"}:
        parser = argparse.ArgumentParser(prog="agentkit")
        sub = parser.add_subparsers(dest="command", required=True)
        m = sub.add_parser("migrate"); m.add_argument("--db", default=None)
        b = sub.add_parser("backup"); b.add_argument("--db", default=None); b.add_argument("--out", required=True)
        r = sub.add_parser("restore"); r.add_argument("--backup", required=True); r.add_argument("--db", default=None)
        e = sub.add_parser("export"); e.add_argument("--db", default=None); e.add_argument("--out", required=True)
        sub.add_parser("version")
        args = parser.parse_args(argv)
        if args.command == "version":
            print("0.2.2"); return
        db = getattr(args, "db", None) or os.getenv("AGENTKIT_DB", "data/agentkit.db")
        if args.command == "migrate":
            s = Store(db); print("schema", s.schema_version(), "db", s.path); return
        if args.command == "backup":
            print("backup", backup_database(db, args.out)); return
        if args.command == "restore":
            print("restore", restore_database(args.backup, db)); return
        if args.command == "export":
            print("export", export_json_file(db, args.out)); return
    uvicorn.run("agentkit.api:create_app", factory=True,
                host=os.getenv("AGENTKIT_HOST", "127.0.0.1"),
                port=int(os.getenv("AGENTKIT_PORT", "8000")))


if __name__ == "__main__":
    main()
