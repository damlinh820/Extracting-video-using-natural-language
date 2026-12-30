"""SQLite engine and session lifecycle management."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel, create_engine

# Ensure table metadata is registered before create_all
from backend.db import models as _models  # noqa: F401


def _configure_sqlite_pragma(dbapi_connection, _connection_record) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL;")
    cursor.execute("PRAGMA synchronous=NORMAL;")
    cursor.execute("PRAGMA foreign_keys=ON;")
    cursor.execute("PRAGMA busy_timeout=5000;")
    cursor.close()


def create_sqlite_engine(db_path: Path) -> Engine:
    """Create a SQLite engine with WAL mode and foreign key constraints enabled."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    url = f"sqlite:///{db_path.as_posix()}"
    engine = create_engine(
        url,
        echo=False,
        connect_args={"check_same_thread": False},
    )
    event.listen(engine, "connect", _configure_sqlite_pragma)
    return engine


def init_db(engine: Engine) -> None:
    """Create all tables and indexes if they do not exist."""
    SQLModel.metadata.create_all(engine)


def get_session_dep(engine: Engine):
    """Build a FastAPI dependency yielding a SQLModel Session."""

    def _get_session() -> Generator[Session, None, None]:
        with Session(engine) as session:
            yield session

    return _get_session
