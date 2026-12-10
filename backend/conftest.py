import pytest
from fastapi.testclient import TestClient

import main
from db import Database
from rooms import RoomRegistry


@pytest.fixture(autouse=True)
def isolated(tmp_path):
    """Every test gets empty rooms and its own throwaway database."""
    main.registry = RoomRegistry()
    main.db = Database(f"sqlite:///{tmp_path / 'test.db'}")
    yield
    main.db = None


@pytest.fixture
def client():
    # Context-managed so every socket shares ONE event loop, like production.
    with TestClient(main.app) as c:
        yield c
