"""SQLite migrations for personal accounts and privately owned research."""

import json
import sqlite3
from pathlib import Path


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=15)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        return connection

    def migrate(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("BEGIN IMMEDIATE")
            db.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations "
                "(version INTEGER PRIMARY KEY)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS users (id TEXT PRIMARY KEY, "
                "username TEXT NOT NULL, username_key TEXT NOT NULL UNIQUE, "
                "password_hash TEXT NOT NULL, recovery_hash TEXT NOT NULL, "
                "platform_role TEXT NOT NULL CHECK(platform_role IN ('user','admin')), "
                "active INTEGER NOT NULL DEFAULT 1, created_at REAL NOT NULL)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS sessions (token_hash TEXT PRIMARY KEY, "
                "user_id TEXT NOT NULL REFERENCES users(id), csrf_token TEXT NOT NULL, "
                "expires_at REAL NOT NULL)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS auth_attempts (bucket TEXT PRIMARY KEY, "
                "failures INTEGER NOT NULL, resets_at REAL NOT NULL)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS topics (id TEXT PRIMARY KEY, "
                "title TEXT NOT NULL, rules TEXT NOT NULL, profile_keys TEXT NOT NULL, "
                "active INTEGER NOT NULL DEFAULT 1)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS audit_events (id INTEGER PRIMARY KEY "
                "AUTOINCREMENT, actor_id TEXT, company_id TEXT, action TEXT NOT NULL, "
                "details TEXT NOT NULL, created_at REAL NOT NULL)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS interviews (id TEXT PRIMARY KEY, "
                "status TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT "
                "NOT NULL, payload JSON NOT NULL)"
            )
            columns = {row[1] for row in db.execute("PRAGMA table_info(interviews)")}
            for name in ("company_id", "topic_id", "created_by"):
                if name not in columns:
                    db.execute(f"ALTER TABLE interviews ADD COLUMN {name} TEXT")
            db.execute(
                "CREATE INDEX IF NOT EXISTS interviews_owner ON "
                "interviews(created_by,updated_at DESC)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS question_leases (interview_id TEXT "
                "PRIMARY KEY REFERENCES interviews(id) ON DELETE CASCADE, token "
                "TEXT NOT NULL, user_id TEXT NOT NULL, expires_at REAL NOT NULL)"
            )
            if not db.execute(
                "SELECT 1 FROM schema_migrations WHERE version=3"
            ).fetchone():
                self._archive_companies(db)
                # Older payloads can contain authors even when the column is empty.
                # Never infer ownership from company membership or an admin role.
                db.execute(
                    "UPDATE interviews "
                    "SET created_by=json_extract(payload,'$.created_by') "
                    "WHERE created_by IS NULL AND json_extract(payload,'$.created_by') "
                    "IN (SELECT id FROM users)"
                )
                db.execute(
                    "UPDATE interviews SET payload=json_set(payload,'$.created_by',"
                    "created_by) WHERE created_by IS NOT NULL AND "
                    "json_extract(payload,'$.created_by') IS NOT created_by"
                )
                db.execute("INSERT INTO schema_migrations VALUES (3)")
            if not db.execute(
                "SELECT 1 FROM schema_migrations WHERE version=4"
            ).fetchone():
                self._remove_yogurt_dataset(db)
                db.execute("INSERT INTO schema_migrations VALUES (4)")

    @staticmethod
    def _archive_companies(db: sqlite3.Connection) -> None:
        tables = {
            row[0]
            for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        legacy_tables = (
            "member_topics",
            "invitations",
            "memberships",
            "company_topics",
            "companies",
        )
        if not tables.intersection(legacy_tables):
            return
        db.execute(
            "CREATE TABLE IF NOT EXISTS legacy_workspace_archives "
            "(source_table TEXT PRIMARY KEY, payload TEXT NOT NULL)"
        )
        for name in legacy_tables:
            if name in tables:
                rows = [dict(row) for row in db.execute(f"SELECT * FROM {name}")]
                db.execute(
                    "INSERT INTO legacy_workspace_archives VALUES (?,?)",
                    (name, json.dumps(rows, ensure_ascii=False)),
                )
        for name in legacy_tables:
            if name in tables:
                db.execute(f"DROP TABLE {name}")

    @staticmethod
    def _remove_yogurt_dataset(db: sqlite3.Connection) -> None:
        from app.application.provenance import fingerprint

        category_keys = {"yogurt", "yogurts", "йогурт", "йогурты"}
        for row in db.execute("SELECT id,payload,topic_id FROM interviews").fetchall():
            payload = json.loads(row["payload"])
            changed = False
            for respondent in payload.get("respondents", []):
                categories = respondent.get("profile", {}).get("category_behavior", {})
                for key in list(categories):
                    if key.casefold() in category_keys:
                        del categories[key]
                        changed = True
            if (payload.get("topic_id") or row["topic_id"]) in category_keys:
                payload["topic_id"] = None
                payload["topic_snapshot"] = {}
                payload["task_dir"] = None
                payload["task_snapshot"] = None
                provenance = payload.setdefault("provenance", {})
                provenance["skill_text"] = ""
                provenance["categorization_framework"] = ""
                changed = True
            if changed:
                provenance = payload.setdefault("provenance", {})
                provenance["profiles_sha256"] = fingerprint(
                    [
                        respondent["profile"]
                        for respondent in payload.get("respondents", [])
                    ]
                )
                provenance["dataset_migration"] = "removed_yogurt_category"
                db.execute(
                    "UPDATE interviews SET payload=?,topic_id=? WHERE id=?",
                    (
                        json.dumps(payload, ensure_ascii=False),
                        payload.get("topic_id"),
                        row["id"],
                    ),
                )
        db.execute("DELETE FROM topics WHERE lower(id) IN ('yogurt','yogurts')")
