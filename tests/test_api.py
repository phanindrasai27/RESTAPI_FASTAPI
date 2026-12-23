import mongomock
import pytest
from pymongo.errors import OperationFailure
from fastapi.testclient import TestClient

import app as api


@pytest.fixture()
def client(monkeypatch):
    collection = mongomock.MongoClient()["server_db"]["servers"]
    collection.create_index("id", unique=True)
    monkeypatch.setattr(api, "get_collection", lambda: collection)
    return TestClient(api.app)


SERVER = {"id": "srv-1", "name": "web-01", "language": "python", "framework": "fastapi"}


def test_create_then_get_by_id(client):
    created = client.post("/servers/", json=SERVER)
    assert created.status_code == 200
    assert created.json() == SERVER

    fetched = client.get("/servers/", params={"id": "srv-1"})
    assert fetched.status_code == 200
    assert fetched.json() == [SERVER]


def test_create_rejects_a_duplicate_id(client):
    assert client.post("/servers/", json=SERVER).status_code == 200
    again = client.post("/servers/", json=SERVER)
    assert again.status_code == 409


def test_list_returns_every_server(client):
    client.post("/servers/", json=SERVER)
    client.post("/servers/", json={**SERVER, "id": "srv-2", "name": "db-01"})
    listed = client.get("/servers/")
    assert listed.status_code == 200
    assert {row["id"] for row in listed.json()} == {"srv-1", "srv-2"}


def test_get_unknown_id_is_404(client):
    assert client.get("/servers/", params={"id": "missing"}).status_code == 404


def test_update_replaces_a_server(client):
    client.post("/servers/", json=SERVER)
    updated = client.put("/servers/srv-1", json={**SERVER, "framework": "starlette"})
    assert updated.status_code == 200
    assert updated.json()["framework"] == "starlette"
    assert client.get("/servers/", params={"id": "srv-1"}).json()[0]["framework"] == "starlette"


def test_update_unknown_id_is_404(client):
    assert client.put("/servers/missing", json={**SERVER, "id": "missing"}).status_code == 404


def test_update_rejects_a_body_id_that_differs_from_the_path(client):
    client.post("/servers/", json=SERVER)
    mismatched = client.put("/servers/srv-1", json={**SERVER, "id": "srv-9"})
    assert mismatched.status_code == 422
    assert client.get("/servers/", params={"id": "srv-1"}).json() == [SERVER]
    assert client.get("/servers/", params={"id": "srv-9"}).status_code == 404


def test_delete_removes_a_server(client):
    client.post("/servers/", json=SERVER)
    deleted = client.delete("/servers/srv-1")
    assert deleted.status_code == 200
    assert deleted.json() == SERVER
    assert client.get("/servers/", params={"id": "srv-1"}).status_code == 404


def test_delete_unknown_id_is_404(client):
    assert client.delete("/servers/missing").status_code == 404


def test_search_is_case_insensitive(client):
    client.post("/servers/", json=SERVER)
    client.post("/servers/", json={**SERVER, "id": "srv-2", "name": "DB-01"})
    found = client.get("/servers/search/", params={"name": "db"})
    assert found.status_code == 200
    assert [row["id"] for row in found.json()] == ["srv-2"]


def test_search_with_no_match_is_404(client):
    client.post("/servers/", json=SERVER)
    assert client.get("/servers/search/", params={"name": "nothing"}).status_code == 404


def test_the_index_is_built_at_startup(monkeypatch):
    """A request must never be the thing that builds the index."""
    calls = []
    monkeypatch.setattr(api, "get_collection", lambda: calls.append(1) or None)
    with TestClient(api.app):
        pass
    assert calls == [1]


def test_ensure_id_index_builds_the_unique_index():
    collection = mongomock.MongoClient()["server_db"]["servers"]
    collection.insert_one(SERVER)
    api.ensure_id_index(collection)
    assert "id_1" in collection.index_information()
    assert collection.index_information()["id_1"]["unique"] is True


def test_ensure_id_index_names_the_duplicates_and_raises():
    collection = mongomock.MongoClient()["server_db"]["servers"]
    # a database from before the index existed: the duplicates are already stored
    if "id_1" in collection.index_information():
        collection.drop_index("id_1")
    row = {"id": "srv-1", "name": "web-01", "language": "python", "framework": "fastapi"}
    collection.insert_one(dict(row))
    collection.insert_one({**row, "name": "web-02"})
    collection.insert_one({**row, "id": "srv-2"})
    with pytest.raises(RuntimeError) as caught:
        api.ensure_id_index(collection)
    message = str(caught.value)
    assert "'srv-1'" in message
    assert "srv-2" not in message
    assert "duplicate ids" in message


class _FakeClient:
    """A client whose one database hands back the collection the test already holds."""

    def __init__(self, collection):
        self.collection = collection

    def __getitem__(self, name):
        return self if name == "server_db" else self.collection


def test_a_failed_startup_leaves_no_client_behind_and_the_retry_builds_the_index(monkeypatch):
    collection = mongomock.MongoClient()["server_db"]["servers"]
    real_create = collection.create_index
    calls = []

    def flaky(*args, **kwargs):
        calls.append(1)
        if len(calls) == 1:
            raise OperationFailure("E11000 duplicate key error", 11000)
        return real_create(*args, **kwargs)

    monkeypatch.setattr(collection, "create_index", flaky)
    monkeypatch.setattr(api, "duplicate_ids", lambda c, limit=20: ["srv-1"])
    monkeypatch.setattr(api, "MongoClient", lambda *a, **k: _FakeClient(collection))
    monkeypatch.setattr(api, "_client", None)

    with pytest.raises(RuntimeError):
        api.get_collection()
    assert api._client is None, "a client without the index must not be kept"

    assert api.get_collection() is collection
    assert "id_1" in collection.index_information()


def test_a_failure_that_is_not_a_duplicate_is_raised_as_it_is(monkeypatch):
    collection = mongomock.MongoClient()["server_db"]["servers"]

    def denied(*args, **kwargs):
        raise OperationFailure("not authorized on server_db to execute command", 13)

    monkeypatch.setattr(collection, "create_index", denied)
    with pytest.raises(OperationFailure) as caught:
        api.ensure_id_index(collection)
    assert caught.value.code == 13
