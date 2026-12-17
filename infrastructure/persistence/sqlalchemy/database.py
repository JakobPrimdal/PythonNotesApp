import os
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from sqlalchemy import create_engine, event, make_url
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from infrastructure.persistence.sqlalchemy.models import Base


DEFAULT_DATABASE_URL = "sqlite:///notes.db"


def redact_database_url(url: str) -> str:
    return make_url(url).render_as_string(hide_password=True)


class SQLAlchemyDatabase:
    """
    Owns the SQLAlchemy engine and session factory and creates the schema
    on first use.

    The database URL can be overridden with the DATABASE_URL environment
    variable or passed explicitly to the constructor. Defaults to a local
    SQLite file; switching to PostgreSQL requires changing the URL
    (e.g. postgresql+psycopg://user:password@host:5432/notes) and installing
    the optional postgres extra (`pip install -e ".[postgres]"`).
    """

    def __init__(self, url: str | None = None) -> None:
        if url is None:
            url = os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL)

        self._url = str(url)
        engine_url = self._prepare_sqlite_url(self._url)
        self._engine = create_engine(engine_url)
        self._enable_sqlite_foreign_keys(self._engine)
        Base.metadata.create_all(self._engine)
        self._session_factory = sessionmaker(bind=self._engine, expire_on_commit=False)

    @staticmethod
    def _prepare_sqlite_url(url: str) -> str:
        parsed = make_url(url)
        if parsed.get_backend_name() != "sqlite":
            return url
        if not parsed.database or parsed.database == ":memory:":
            return url

        database_path = Path(parsed.database).expanduser()
        database_path.parent.mkdir(parents=True, exist_ok=True)
        return parsed.set(database=str(database_path)).render_as_string(
            hide_password=False
        )

    @staticmethod
    def _enable_sqlite_foreign_keys(engine: Engine) -> None:
        if engine.dialect.name != "sqlite":
            return

        @event.listens_for(engine, "connect")
        def _set_sqlite_foreign_keys(dbapi_connection, connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    @property
    def url(self) -> str:
        return self._url

    @property
    def safe_url(self) -> str:
        return redact_database_url(self._url)

    @property
    def engine(self) -> Engine:
        return self._engine

    @contextmanager
    def session(self) -> Iterator[Session]:
        session = self._session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    @contextmanager
    def read_session(self) -> Iterator[Session]:
        session = self._session_factory()
        try:
            yield session
        finally:
            session.rollback()
            session.close()

    def close(self) -> None:
        self._engine.dispose()
