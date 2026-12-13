# Database connection, session helper, and table setup.

import os
from collections.abc import Generator
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BACKEND_DIR / ".env")
DEFAULT_DATABASE_URL = f"sqlite:///{BACKEND_DIR / 'mlops.db'}"


class Base(DeclarativeBase):
    # Base class for all database models.
    pass


def normalize_sqlalchemy_url(database_url: str) -> str:
    # Ensure PostgreSQL URLs use the psycopg v3 SQLAlchemy dialect.
    if database_url.startswith("postgresql://"):
        return database_url.replace("postgresql://", "postgresql+psycopg://", 1)
    if database_url.startswith("postgres://"):
        return database_url.replace("postgres://", "postgresql+psycopg://", 1)
    return database_url


def _make_engine(database_url: str):
    url = normalize_sqlalchemy_url(database_url)
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    return create_engine(url, connect_args=connect_args, pool_pre_ping=True, future=True)


engine = _make_engine(os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL))
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def configure_database(database_url: str) -> None:
    # Rebind the global engine and session factory (used in tests or runtime config).
    global engine
    engine.dispose()
    engine = _make_engine(database_url)
    SessionLocal.configure(bind=engine)


def init_db() -> None:
    # Create all database tables if they do not exist.
    from app.db import models  # noqa: F401

    Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    # Yield a scoped SQLAlchemy session per FastAPI request.
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
