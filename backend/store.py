"""Persistence for GetLeads — Postgres when DATABASE_URL is set, else SQLite."""

from __future__ import annotations

import json
import logging
import os
import sqlite3
import threading
from pathlib import Path
from typing import Any, Protocol

log = logging.getLogger("getleads.store")

_lock = threading.RLock()
_backend: str = "sqlite"
_sqlite: sqlite3.Connection | None = None
_pg: Any = None
DB_PATH: Path | None = None
DATABASE_URL: str | None = None

SCHEMA_SQLITE = """
CREATE TABLE IF NOT EXISTS saved_icps (
  id TEXT PRIMARY KEY,
  payload TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS knowledge (
  id TEXT PRIMARY KEY,
  payload TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS contacts (
  id TEXT PRIMARY KEY,
  payload TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  status TEXT,
  company_norm TEXT,
  linkedin_norm TEXT
);
CREATE TABLE IF NOT EXISTS runs (
  id TEXT PRIMARY KEY,
  payload TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  status TEXT,
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS meta (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
"""

SCHEMA_PG = [
    """
    CREATE TABLE IF NOT EXISTS saved_icps (
      id TEXT PRIMARY KEY,
      payload TEXT NOT NULL,
      updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS knowledge (
      id TEXT PRIMARY KEY,
      payload TEXT NOT NULL,
      updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS contacts (
      id TEXT PRIMARY KEY,
      payload TEXT NOT NULL,
      updated_at TEXT NOT NULL,
      status TEXT,
      company_norm TEXT,
      linkedin_norm TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS runs (
      id TEXT PRIMARY KEY,
      payload TEXT NOT NULL,
      updated_at TEXT NOT NULL,
      status TEXT,
      created_at TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS meta (
      key TEXT PRIMARY KEY,
      value TEXT NOT NULL
    )
    """,
]


class _Cursor(Protocol):
    def fetchone(self) -> Any: ...
    def fetchall(self) -> list[Any]: ...
    rowcount: int


def _normalize_database_url(url: str) -> str:
    # Railway / Heroku sometimes use postgres://
    if url.startswith("postgres://"):
        return "postgresql://" + url[len("postgres://") :]
    return url


def init_db(path: Path | None = None) -> None:
    """Open Postgres if DATABASE_URL is set; otherwise SQLite at path."""
    global _backend, _sqlite, _pg, DB_PATH, DATABASE_URL
    url = (os.getenv("DATABASE_URL") or "").strip()
    with _lock:
        if url:
            try:
                import psycopg
                from psycopg.rows import dict_row
            except ImportError as exc:
                raise RuntimeError(
                    "DATABASE_URL is set but psycopg is not installed. "
                    "pip install 'psycopg[binary]'"
                ) from exc
            DATABASE_URL = _normalize_database_url(url)
            if _pg is not None:
                try:
                    _pg.close()
                except Exception:
                    pass
            _pg = psycopg.connect(DATABASE_URL, row_factory=dict_row, autocommit=False)
            _pg.execute("SELECT 1")
            for stmt in SCHEMA_PG:
                _pg.execute(stmt)
            _pg.commit()
            _backend = "postgres"
            DB_PATH = None
            if _sqlite is not None:
                try:
                    _sqlite.close()
                except Exception:
                    pass
                _sqlite = None
            log.info("Postgres ready")
            return

        if path is None:
            raise ValueError("SQLite path required when DATABASE_URL is unset")
        DB_PATH = path
        DATABASE_URL = None
        path.parent.mkdir(parents=True, exist_ok=True)
        if _sqlite is not None:
            try:
                _sqlite.close()
            except Exception:
                pass
        _sqlite = sqlite3.connect(str(path), check_same_thread=False)
        _sqlite.row_factory = sqlite3.Row
        _sqlite.execute("PRAGMA journal_mode=WAL;")
        _sqlite.execute("PRAGMA foreign_keys=ON;")
        _sqlite.executescript(SCHEMA_SQLITE)
        _sqlite.commit()
        _backend = "sqlite"
        if _pg is not None:
            try:
                _pg.close()
            except Exception:
                pass
            _pg = None
        log.info("SQLite ready at %s", path)


def backend_name() -> str:
    return _backend


def _execute(sql: str, params: tuple[Any, ...] = ()) -> _Cursor:
    if _backend == "postgres":
        if _pg is None:
            raise RuntimeError("Postgres not initialized")
        # psycopg uses %s placeholders
        pg_sql = sql.replace("?", "%s")
        return _pg.execute(pg_sql, params)
    if _sqlite is None:
        raise RuntimeError("SQLite not initialized")
    return _sqlite.execute(sql, params)


def _commit() -> None:
    if _backend == "postgres":
        if _pg is None:
            raise RuntimeError("Postgres not initialized")
        _pg.commit()
    else:
        if _sqlite is None:
            raise RuntimeError("SQLite not initialized")
        _sqlite.commit()


def _row_val(row: Any, key: str) -> Any:
    if row is None:
        return None
    if isinstance(row, dict):
        return row.get(key)
    return row[key]


def _get_meta(key: str) -> str | None:
    row = _execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
    if not row:
        return None
    return str(_row_val(row, "value"))


def _set_meta(key: str, value: str) -> None:
    _execute(
        "INSERT INTO meta(key, value) VALUES(?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, value),
    )
    _commit()


DEFAULT_SETTINGS: dict[str, Any] = {
    "follow_up_days": 5,
    "sender_name": "",
    "sender_linkedin": "",
    "sender_email": "",
    "sender_phone": "",
}


def get_settings() -> dict[str, Any]:
    raw = _get_meta("app_settings")
    settings = dict(DEFAULT_SETTINGS)
    if raw:
        try:
            data = json.loads(raw)
            if isinstance(data, dict):
                settings.update(data)
        except json.JSONDecodeError:
            pass
    try:
        days = int(settings.get("follow_up_days", 5))
    except (TypeError, ValueError):
        days = 5
    settings["follow_up_days"] = max(1, min(60, days))
    return settings


def _clean_sender(value: Any, label: str) -> str:
    text = str(value or "").strip()
    if len(text) > 200:
        raise ValueError(f"{label} is too long")
    return text


def update_settings(patch: dict[str, Any]) -> dict[str, Any]:
    current = get_settings()
    if "follow_up_days" in patch:
        try:
            days = int(patch["follow_up_days"])
        except (TypeError, ValueError):
            raise ValueError("follow_up_days must be a number") from None
        current["follow_up_days"] = max(1, min(60, days))
    for key, label in (
        ("sender_name", "Your name"),
        ("sender_linkedin", "LinkedIn"),
        ("sender_email", "Email"),
        ("sender_phone", "Phone"),
    ):
        if key not in patch:
            continue
        current[key] = _clean_sender(patch.get(key), label)
    linkedin = current.get("sender_linkedin") or ""
    if linkedin and "linkedin.com" not in linkedin.lower():
        raise ValueError("LinkedIn should be your linkedin.com profile link")
    email = current.get("sender_email") or ""
    if email and "@" not in email:
        raise ValueError("Enter a real email address")
    with _lock:
        _set_meta("app_settings", json.dumps(current, ensure_ascii=False))
    return get_settings()


def get_follow_up_days() -> int:
    return int(get_settings()["follow_up_days"])


def _loads(raw: str) -> dict[str, Any]:
    data = json.loads(raw)
    return data if isinstance(data, dict) else {}


def _dumps(item: dict[str, Any]) -> str:
    return json.dumps(item, ensure_ascii=False)


def list_saved_icps() -> list[dict[str, Any]]:
    with _lock:
        rows = _execute(
            "SELECT payload FROM saved_icps ORDER BY updated_at DESC"
        ).fetchall()
    return [_loads(_row_val(r, "payload")) for r in rows]


def get_saved_icp(icp_id: str) -> dict[str, Any] | None:
    with _lock:
        row = _execute(
            "SELECT payload FROM saved_icps WHERE id = ?", (icp_id,)
        ).fetchone()
    return _loads(_row_val(row, "payload")) if row else None


def put_saved_icp(item: dict[str, Any]) -> dict[str, Any]:
    with _lock:
        _execute(
            "INSERT INTO saved_icps(id, payload, updated_at) VALUES(?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET payload = excluded.payload, "
            "updated_at = excluded.updated_at",
            (
                item["id"],
                _dumps(item),
                item.get("updated_at") or item.get("created_at") or "",
            ),
        )
        _commit()
    return dict(item)


def delete_saved_icp(icp_id: str) -> bool:
    with _lock:
        cur = _execute("DELETE FROM saved_icps WHERE id = ?", (icp_id,))
        _commit()
        return cur.rowcount > 0


def list_knowledge(limit: int | None = None) -> list[dict[str, Any]]:
    with _lock:
        sql = "SELECT payload FROM knowledge ORDER BY updated_at DESC"
        if limit is not None:
            rows = _execute(sql + " LIMIT ?", (max(0, limit),)).fetchall()
        else:
            rows = _execute(sql).fetchall()
    return [_loads(_row_val(r, "payload")) for r in rows]


def get_knowledge(entry_id: str) -> dict[str, Any] | None:
    with _lock:
        row = _execute(
            "SELECT payload FROM knowledge WHERE id = ?", (entry_id,)
        ).fetchone()
    return _loads(_row_val(row, "payload")) if row else None


def put_knowledge(item: dict[str, Any]) -> dict[str, Any]:
    with _lock:
        _execute(
            "INSERT INTO knowledge(id, payload, updated_at) VALUES(?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET payload = excluded.payload, "
            "updated_at = excluded.updated_at",
            (
                item["id"],
                _dumps(item),
                item.get("updated_at") or item.get("created_at") or "",
            ),
        )
        _commit()
    return dict(item)


def delete_knowledge(entry_id: str) -> bool:
    with _lock:
        cur = _execute("DELETE FROM knowledge WHERE id = ?", (entry_id,))
        _commit()
        return cur.rowcount > 0


def list_contacts() -> list[dict[str, Any]]:
    with _lock:
        rows = _execute(
            "SELECT payload FROM contacts ORDER BY updated_at DESC"
        ).fetchall()
    return [_loads(_row_val(r, "payload")) for r in rows]


def get_contact(contact_id: str) -> dict[str, Any] | None:
    with _lock:
        row = _execute(
            "SELECT payload FROM contacts WHERE id = ?", (contact_id,)
        ).fetchone()
    return _loads(_row_val(row, "payload")) if row else None


def put_contact(
    item: dict[str, Any], *, company_norm: str = "", linkedin_norm: str = ""
) -> dict[str, Any]:
    with _lock:
        _execute(
            "INSERT INTO contacts(id, payload, updated_at, status, company_norm, linkedin_norm) "
            "VALUES(?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET payload = excluded.payload, "
            "updated_at = excluded.updated_at, status = excluded.status, "
            "company_norm = excluded.company_norm, linkedin_norm = excluded.linkedin_norm",
            (
                item["id"],
                _dumps(item),
                item.get("updated_at") or item.get("created_at") or "",
                item.get("status"),
                company_norm,
                linkedin_norm,
            ),
        )
        _commit()
    return dict(item)


def delete_contact(contact_id: str) -> bool:
    with _lock:
        cur = _execute("DELETE FROM contacts WHERE id = ?", (contact_id,))
        _commit()
        return cur.rowcount > 0


def find_contact_by_keys(
    *, person_key: str, linkedin_norm: str = ""
) -> dict[str, Any] | None:
    with _lock:
        rows = _execute("SELECT payload, linkedin_norm FROM contacts").fetchall()
    for row in rows:
        item = _loads(_row_val(row, "payload"))
        li = (_row_val(row, "linkedin_norm") or "").strip()
        if linkedin_norm and li and li == linkedin_norm:
            return item
        name = (item.get("name") or "").strip().lower()
        company = (item.get("company") or "").strip().lower()
        key = f"nc:{name}|{company}"
        if person_key.startswith("li:") and linkedin_norm and li == linkedin_norm:
            return item
        if person_key == key:
            return item
        if person_key.startswith("li:") and item.get("linkedin_url"):
            pass
    return None


def list_runs() -> list[dict[str, Any]]:
    with _lock:
        rows = _execute(
            "SELECT payload FROM runs ORDER BY created_at DESC"
        ).fetchall()
    return [_loads(_row_val(r, "payload")) for r in rows]


def get_run(run_id: str) -> dict[str, Any] | None:
    with _lock:
        row = _execute("SELECT payload FROM runs WHERE id = ?", (run_id,)).fetchone()
    return _loads(_row_val(row, "payload")) if row else None


def put_run(item: dict[str, Any]) -> dict[str, Any]:
    with _lock:
        _execute(
            "INSERT INTO runs(id, payload, updated_at, status, created_at) "
            "VALUES(?, ?, ?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET payload = excluded.payload, "
            "updated_at = excluded.updated_at, status = excluded.status",
            (
                item["id"],
                _dumps(item),
                item.get("updated_at") or "",
                item.get("status"),
                item.get("created_at") or "",
            ),
        )
        _commit()
    return dict(item)


def delete_run(run_id: str) -> bool:
    with _lock:
        cur = _execute("DELETE FROM runs WHERE id = ?", (run_id,))
        _commit()
        return cur.rowcount > 0


def _is_smoke_contact(item: dict[str, Any]) -> bool:
    li = (item.get("linkedin_url") or "").lower()
    msg = (item.get("first_message") or "").strip()
    return (
        "sara-test" in li
        or msg == "Hi Sara"
        or (item.get("name") == "Sara Bekele" and not item.get("title"))
    )


def _is_smoke_knowledge(item: dict[str, Any]) -> bool:
    obs = (item.get("observation") or "").strip()
    return (
        obs == "Lead with a concrete operational pain, not a product tour."
        and item.get("source") == "manual"
    )


def migrate_json_files(data_dir: Path) -> None:
    """One-time import from legacy JSON files. Skips smoke-test rows."""
    if _get_meta("migrated_json_v1") == "1":
        return

    def _is_demo_icp(item: dict[str, Any]) -> bool:
        return (item.get("name") or "").strip().lower().startswith("demo")

    mapping = [
        ("saved_icps.json", "saved_icps", put_saved_icp, _is_demo_icp),
        ("knowledge_base.json", "knowledge", put_knowledge, _is_smoke_knowledge),
        ("contacts.json", "contacts", None, _is_smoke_contact),
    ]
    imported = 0
    skipped = 0
    for filename, kind, putter, skip_fn in mapping:
        path = data_dir / filename
        if not path.exists():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            log.warning("Skip migrate %s: %s", filename, exc)
            continue
        items = (
            data
            if isinstance(data, list)
            else list(data.values())
            if isinstance(data, dict)
            else []
        )
        for item in items:
            if not isinstance(item, dict) or not item.get("id"):
                continue
            if skip_fn and skip_fn(item):
                skipped += 1
                continue
            if kind == "saved_icps":
                put_saved_icp(item)
            elif kind == "knowledge":
                put_knowledge(item)
            elif kind == "contacts":
                put_contact(
                    item,
                    company_norm=(item.get("company") or "").strip().lower(),
                    linkedin_norm=(item.get("linkedin_url") or "")
                    .strip()
                    .lower()
                    .split("?")[0]
                    .rstrip("/"),
                )
            imported += 1

        bak = path.with_suffix(path.suffix + ".bak")
        try:
            if not bak.exists():
                path.rename(bak)
            else:
                path.unlink(missing_ok=True)
        except Exception as exc:
            log.warning("Could not archive %s: %s", path, exc)

    _set_meta("migrated_json_v1", "1")
    log.info("JSON migrate done: imported=%s skipped_smoke=%s", imported, skipped)
