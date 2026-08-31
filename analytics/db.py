"""Database connection helpers for the analytics layer.

Provides a SQLAlchemy engine and session factory that all analytics modules
use to query the TimescaleDB historian.  Connection string is read from the
DATABASE_URL environment variable (or ../.env file).
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

# Load .env from project root (two levels up from analytics/)
_env_paths = [
    Path(__file__).resolve().parent.parent / ".env",
    Path(__file__).resolve().parent / ".env",
]
for p in _env_paths:
    if p.exists():
        load_dotenv(p)
        break

_DEFAULT_DB_URL = "postgresql://smi_user:smi_password_placeholder@localhost:5432/smi_db"


@lru_cache(maxsize=1)
def get_engine(database_url: str | None = None) -> Engine:
    """Create or return a cached SQLAlchemy engine.

    Parameters
    ----------
    database_url : str, optional
        PostgreSQL connection string.  Falls back to the ``DATABASE_URL``
        environment variable, then to the built-in default.

    Returns
    -------
    sqlalchemy.engine.Engine
    """
    url = database_url or os.getenv("DATABASE_URL", _DEFAULT_DB_URL)
    return create_engine(url, pool_pre_ping=True, pool_size=5, max_overflow=10)


def get_session(engine: Engine | None = None) -> Session:
    """Open a new SQLAlchemy ORM session.

    Parameters
    ----------
    engine : Engine, optional
        SQLAlchemy engine to bind the session to.  Uses :func:`get_engine`
        if not provided.
    """
    eng = engine or get_engine()
    factory = sessionmaker(bind=eng)
    return factory()


def execute_raw(sql: str, params: dict | None = None, engine: Engine | None = None) -> list[dict]:
    """Execute a raw SQL query and return rows as list of dicts.

    Useful for analytics queries that are easier expressed in raw SQL
    (e.g. TimescaleDB ``time_bucket`` functions).
    """
    eng = engine or get_engine()
    with eng.connect() as conn:
        result = conn.execute(text(sql), params or {})
        columns = list(result.keys())
        return [dict(zip(columns, row)) for row in result.fetchall()]
