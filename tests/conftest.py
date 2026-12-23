"""Shared pytest fixtures for PROJECT FORGE test suite."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from forge.api.app import create_app
from forge.config import AppSettings
from forge.engine.orchestrator import ForgeOrchestrator
from forge.storage.sqlite_store import ForgeStore

PROJECT_ROOT = Path(__file__).resolve().parents[1]
VALIDATION_FIXTURE = PROJECT_ROOT / "validation_fixture"


@pytest.fixture
def project_root() -> Path:
    return PROJECT_ROOT


@pytest.fixture
def validation_fixture_path() -> Path:
    assert VALIDATION_FIXTURE.is_dir(), f"Missing validation_fixture at {VALIDATION_FIXTURE}"
    return VALIDATION_FIXTURE


@pytest.fixture
def mutable_fixture_copy(tmp_path: Path) -> Path:
    dest = tmp_path / "mutable_fixture"
    shutil.copytree(VALIDATION_FIXTURE, dest)
    return dest


@pytest.fixture
def temp_db_path(tmp_path: Path) -> Path:
    return tmp_path / "forge_test.db"


@pytest.fixture
def store(temp_db_path: Path) -> ForgeStore:
    return ForgeStore(temp_db_path)


@pytest.fixture
def orchestrator(store: ForgeStore) -> ForgeOrchestrator:
    return ForgeOrchestrator(store)


@pytest.fixture
def api_client(temp_db_path: Path) -> TestClient:
    settings = AppSettings(db_path=temp_db_path, log_level="WARNING")
    app = create_app(settings=settings)
    return TestClient(app)
