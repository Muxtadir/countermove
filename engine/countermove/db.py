"""Tiny SQLite layer for the demo queue.

Holds the ranked queue of stalled deals and their next owner. The deal *content*
(messages, commitments) lives in the fixtures module for the demo; the DB stores
queue metadata and seeds it on first run. Kept deliberately small.
"""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

from . import fixtures

SCHEMA = """
CREATE TABLE IF NOT EXISTS deal (
    deal_id       TEXT PRIMARY KEY,
    creator       TEXT NOT NULL,
    brand         TEXT NOT NULL,
    headline      TEXT NOT NULL,
    next_owner    TEXT NOT NULL,
    rank          INTEGER NOT NULL
);
"""

SEED = [
    (fixtures.DEAL_ID, fixtures.CREATOR, "Northline", "Exclusivity conflict", "manager", 1),
    *(
        (key, c.creator, c.brand, c.headline, c.owner.value, rank)
        for rank, (key, c) in enumerate(fixtures.CASES.items(), 2)
    ),
]


def db_path() -> Path:
    return Path(os.environ.get("COUNTERMOVE_DB", "countermove.sqlite3"))


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(db_path())
    conn.row_factory = sqlite3.Row
    return conn


def init_db(reset: bool = False) -> None:
    conn = connect()
    try:
        if reset:
            conn.execute("DROP TABLE IF EXISTS deal")
        conn.executescript(SCHEMA)
        conn.executemany(
            "INSERT OR IGNORE INTO deal (deal_id, creator, brand, headline, next_owner, rank) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            SEED,
        )
        conn.commit()
    finally:
        conn.close()


def queue() -> list[dict]:
    conn = connect()
    try:
        rows = conn.execute("SELECT * FROM deal ORDER BY rank ASC").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()
