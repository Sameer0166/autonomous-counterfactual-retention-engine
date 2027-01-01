"""Encrypted, timestamped database snapshots with rotation.

    python -m app.backup run                      # create a backup now
    python -m app.backup verify <file>            # decrypt and count rows
    python -m app.backup restore <file> <new.db>  # rebuild into a new SQLite file
    python -m app.backup new-key                  # print a value for BACKUP_ENCRYPTION_KEY
"""
import gzip
import json
import os
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from app import db_store
from app.config import ROOT, get_int, get_setting
from app.logging_utils import log_event

# Sessions and rate-limit counters are transient and deliberately left out.
_DUMP = {
    "users": "SELECT * FROM users ORDER BY id",
    "user_events": "SELECT * FROM user_events ORDER BY id",
    "user_scenarios": "SELECT * FROM user_scenarios ORDER BY id",
}


class BackupError(RuntimeError):
    pass


def backup_dir() -> Path:
    return Path(get_setting("BACKUP_DIR") or ROOT / "backups")


def _cipher() -> Fernet:
    key = get_setting("BACKUP_ENCRYPTION_KEY")
    if not key:
        raise BackupError("BACKUP_ENCRYPTION_KEY is not set; refusing to write an unencrypted backup.")
    try:
        return Fernet(key.encode())
    except ValueError as exc:
        raise BackupError("BACKUP_ENCRYPTION_KEY is not a valid key (run: python -m app.backup new-key).") from exc


def list_backups() -> list[Path]:
    return sorted(backup_dir().glob("backup-*.json.gz.enc"), reverse=True)


def create_backup() -> Path:
    cipher = _cipher()
    with db_store.connect() as db:
        # An empty fallback database must never rotate good cloud backups away.
        if db_store.database_url() and db.backend != "postgres":
            raise BackupError("The cloud database is unreachable; no backup was taken.")
        tables = {name: db.frame(sql).astype(object) for name, sql in _DUMP.items()}
        backend = db.backend
    payload = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "backend": backend,
        "tables": {n: f.where(f.notna(), None).to_dict(orient="records") for n, f in tables.items()},
    }
    blob = cipher.encrypt(gzip.compress(json.dumps(payload, default=str).encode()))
    folder = backup_dir()
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
    target = folder / f"backup-{stamp}.json.gz.enc"
    partial = target.with_suffix(".tmp")
    partial.write_bytes(blob)
    os.chmod(partial, 0o600)
    partial.replace(target)
    for old in list_backups()[max(1, get_int("BACKUP_KEEP", 7)):]:
        old.unlink()
    log_event("backup.created", file=target.name, backend=backend)
    return target


def backup_if_due(max_age_hours: int = 24) -> Path | None:
    """Called by the dashboard; does nothing unless backups are configured and the last one is old."""
    if not get_setting("BACKUP_ENCRYPTION_KEY"):
        return None
    existing = list_backups()
    if existing and time.time() - existing[0].stat().st_mtime < max_age_hours * 3600:
        return None
    return create_backup()


def read_backup(path: str | Path) -> dict:
    try:
        return json.loads(gzip.decompress(_cipher().decrypt(Path(path).read_bytes())))
    except InvalidToken as exc:
        raise BackupError("Wrong key, or the backup file is damaged.") from exc


def restore_to_sqlite(path: str | Path, destination: str | Path) -> dict:
    """Never restores over an existing database; promote the new file by hand after checking it."""
    destination = Path(destination)
    if destination.exists():
        raise BackupError("Destination already exists; choose a new file name.")
    data = read_backup(path)
    conn = sqlite3.connect(destination)
    try:
        db = db_store.Database(conn, "sqlite")
        for ddl in db_store._TABLES.values():
            db.execute(ddl.format(pk="INTEGER PRIMARY KEY AUTOINCREMENT", real="REAL"))
        for table, column, spec in db_store._NEW_COLUMNS:
            db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {spec}")
        counts = {}
        for table in _DUMP:
            known = db_store._existing_columns(db, table)
            for row in data["tables"][table]:
                columns = [c for c in row if c in known]  # column names are checked against the schema
                marks = ", ".join("?" for _ in columns)
                db.execute(
                    f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({marks})",  # nosec B608
                    tuple(row[c] for c in columns),
                )
            counts[table] = len(data["tables"][table])
        conn.commit()
    finally:
        conn.close()
    return counts


def main(argv: list[str]) -> int:
    try:
        if argv == ["new-key"]:
            print(Fernet.generate_key().decode())
        elif argv == ["run"]:
            print(create_backup())
        elif len(argv) == 2 and argv[0] == "verify":
            print({n: len(rows) for n, rows in read_backup(argv[1])["tables"].items()})
        elif len(argv) == 3 and argv[0] == "restore":
            print(restore_to_sqlite(argv[1], argv[2]))
        else:
            print(__doc__)
            return 2
    except (BackupError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
