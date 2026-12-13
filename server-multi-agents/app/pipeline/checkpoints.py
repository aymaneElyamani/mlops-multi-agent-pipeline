# Checkpoint setup: use PostgresSaver for PostgreSQL, or InMemorySaver otherwise.

import os
import threading

from langgraph.checkpoint.memory import InMemorySaver

_lock = threading.Lock()
_checkpointer = None
_pg_pool = None


def _psycopg_conn_string(database_url: str) -> str:
    if database_url.startswith("postgresql+psycopg://"):
        return database_url.replace("postgresql+psycopg://", "postgresql://", 1)
    if database_url.startswith("postgres://"):
        return database_url.replace("postgres://", "postgresql://", 1)
    return database_url


def get_checkpointer():
    # Return a PostgresSaver when DATABASE_URL points to PostgreSQL, else InMemorySaver.
    global _checkpointer, _pg_pool
    if _checkpointer is not None:
        return _checkpointer

    with _lock:
        if _checkpointer is not None:
            return _checkpointer

        database_url = os.getenv("DATABASE_URL", "").strip()
        if database_url.startswith(("postgresql://", "postgresql+psycopg://", "postgres://")):
            from langgraph.checkpoint.postgres import PostgresSaver
            from psycopg_pool import ConnectionPool

            conn_str = _psycopg_conn_string(database_url)
            _pg_pool = ConnectionPool(
                conninfo=conn_str,
                max_size=10,
                kwargs={"autocommit": True, "prepare_threshold": 0},
            )
            saver = PostgresSaver(_pg_pool)
            saver.setup()
            _checkpointer = saver
            return _checkpointer

        _checkpointer = InMemorySaver()
        return _checkpointer


def close_checkpointer() -> None:
    # Close any open PostgreSQL connection pool and reset the cached checkpointer.
    global _checkpointer, _pg_pool
    with _lock:
        if _pg_pool is not None:
            _pg_pool.close()
            _pg_pool = None
        _checkpointer = None
