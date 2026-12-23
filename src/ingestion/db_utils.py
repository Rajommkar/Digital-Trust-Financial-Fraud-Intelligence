"""Database connection and SQL execution helpers."""

from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv
import psycopg
from sqlalchemy import URL, create_engine, Engine


def get_db_params() -> dict[str, str]:
    """Load PostgreSQL connection parameters from .env."""
    load_dotenv()
    required = ["DB_HOST", "DB_PORT", "DB_NAME", "DB_USER", "DB_PASSWORD"]
    params = {k: os.getenv(k, "") for k in required}
    missing = [k for k, v in params.items() if not v]
    if missing:
        raise EnvironmentError(f"Missing required DB environment variables: {missing}")
    return params


def get_psycopg_connection() -> psycopg.Connection:
    """Create a psycopg3 connection to PostgreSQL."""
    p = get_db_params()
    return psycopg.connect(
        host=p["DB_HOST"],
        port=int(p["DB_PORT"]),
        dbname=p["DB_NAME"],
        user=p["DB_USER"],
        password=p["DB_PASSWORD"],
    )


def get_sqlalchemy_engine() -> Engine:
    """Create a SQLAlchemy engine for PostgreSQL using psycopg3 (safe for special chars in passwords)."""
    p = get_db_params()
    url = URL.create(
        drivername="postgresql+psycopg",
        username=p["DB_USER"],
        password=p["DB_PASSWORD"],
        host=p["DB_HOST"],
        port=int(p["DB_PORT"]),
        database=p["DB_NAME"],
    )
    return create_engine(url, pool_pre_ping=True)


def execute_sql_file(sql_path: str | Path) -> None:
    """Execute a SQL script file against PostgreSQL."""
    path = Path(sql_path)
    if not path.exists():
        raise FileNotFoundError(f"SQL file not found: {path}")
    sql_text = path.read_text(encoding="utf-8")
    with get_psycopg_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql_text)
        conn.commit()
