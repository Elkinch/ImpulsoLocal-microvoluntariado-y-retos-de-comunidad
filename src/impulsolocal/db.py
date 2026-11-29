"""Contenedor C4 "Base de datos". El prototipo usa SQLite; el esquema es portable a PostgreSQL."""
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

ISO = "%Y-%m-%dT%H:%M:%S"

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  role TEXT NOT NULL CHECK(role IN ('voluntario','organizador')),
  skills TEXT NOT NULL DEFAULT '[]',
  interests TEXT NOT NULL DEFAULT '[]'
);
CREATE TABLE IF NOT EXISTS challenges(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  organizer_id INTEGER NOT NULL REFERENCES users(id),
  title TEXT NOT NULL,
  skills TEXT NOT NULL DEFAULT '[]',
  starts_at TEXT NOT NULL,
  ends_at TEXT NOT NULL,
  capacity INTEGER NOT NULL CHECK(capacity > 0),
  closing_criteria TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'abierto' CHECK(status IN ('abierto','cancelado','cerrado'))
);
CREATE TABLE IF NOT EXISTS applications(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  challenge_id INTEGER NOT NULL REFERENCES challenges(id),
  user_id INTEGER NOT NULL REFERENCES users(id),
  status TEXT NOT NULL DEFAULT 'postulado'
    CHECK(status IN ('postulado','confirmado','en_espera','retirada','cancelada_por_reto')),
  created_at TEXT NOT NULL,
  waitlisted_at TEXT
);
CREATE TABLE IF NOT EXISTS evidences(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  application_id INTEGER NOT NULL REFERENCES applications(id),
  filename TEXT NOT NULL,
  path TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS outbox(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  challenge_id INTEGER,
  recipient_id INTEGER NOT NULL REFERENCES users(id),
  kind TEXT NOT NULL,
  payload TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pendiente' CHECK(status IN ('pendiente','enviado','fallido')),
  attempts INTEGER NOT NULL DEFAULT 0,
  next_attempt_at TEXT NOT NULL,
  last_error TEXT,
  created_at TEXT NOT NULL,
  sent_at TEXT
);
"""


def utcnow_iso():
    return datetime.now(timezone.utc).strftime(ISO)


def connect(path):
    # isolation_level=None: autocommit; las transacciones se abren explicitamente.
    conn = sqlite3.connect(path, timeout=15, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db(conn):
    conn.executescript(SCHEMA)


@contextmanager
def transaction(conn):
    """BEGIN IMMEDIATE toma el bloqueo de escritura antes de leer.

    Serializa las confirmaciones concurrentes (RNF-1). En PostgreSQL el equivalente
    es SELECT ... FOR UPDATE sobre el reto.
    """
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    else:
        conn.execute("COMMIT")
