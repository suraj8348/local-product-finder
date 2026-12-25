"""Pytest fixtures supporting SQLite WAL and MySQL 8 (TEST_DATABASE_URL)."""

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.database import Base, create_db_engine, get_db
from app.main import create_app


@pytest.fixture()
def test_engine(tmp_path: Path):
    db_url = os.getenv("TEST_DATABASE_URL") or f"sqlite:///{(tmp_path / 'test_lpf.db').as_posix()}"
    engine = create_db_engine(db_url)
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    try:
        yield engine
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def session_factory(test_engine):
    return sessionmaker(bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False)


@pytest.fixture()
def app(session_factory, tmp_path: Path):
    os.environ["AUTO_SEED"] = "false"
    os.environ["AUTO_CREATE_TABLES"] = "false"
    os.environ["UPLOAD_FOLDER"] = str(tmp_path / "uploads")
    from app.config import get_settings

    get_settings.cache_clear()
    application = create_app()

    def _override_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    application.dependency_overrides[get_db] = _override_db
    yield application
    application.dependency_overrides.clear()
    get_settings.cache_clear()


@pytest.fixture()
def client(app):
    with TestClient(app) as c:
        yield c
