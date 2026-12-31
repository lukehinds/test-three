"""Black-box tests for the todo API contract (prefix /api)."""
from datetime import datetime

import pytest

TODO_KEYS = {"id", "title", "completed", "created_at"}


def assert_todo_shape(todo):
    assert set(todo) == TODO_KEYS
    assert isinstance(todo["id"], int) and not isinstance(todo["id"], bool)
    assert isinstance(todo["title"], str)
    assert isinstance(todo["completed"], bool)
    assert isinstance(todo["created_at"], str)
    datetime.fromisoformat(todo["created_at"])  # raises if not ISO-8601


# ---------- GET /api/todos ----------

def test_list_empty_on_fresh_db(client):
    r = client.get("/api/todos")
    assert r.status_code == 200
    assert r.json() == []


def test_list_returns_created_todos_ordered_by_id(client, create_todo):
    titles = ["first", "second", "third"]
    created = [create_todo(t) for t in titles]
    r = client.get("/api/todos")
    assert r.status_code == 200
    body = r.json()
    assert [t["title"] for t in body] == titles
    ids = [t["id"] for t in body]
    assert ids == sorted(ids)
    assert len(set(ids)) == 3
    assert body == created
    for t in body:
        assert_todo_shape(t)


def test_list_order_by_id_not_by_update(client, create_todo):
    a = create_todo("a")
    b = create_todo("b")
    client.patch(f"/api/todos/{a['id']}", json={"title": "a edited"})
    body = client.get("/api/todos").json()
    assert [t["id"] for t in body] == [a["id"], b["id"]]


# ---------- POST /api/todos ----------

def test_create_returns_201_and_todo(client):
    r = client.post("/api/todos", json={"title": "buy milk"})
    assert r.status_code == 201
    todo = r.json()
    assert_todo_shape(todo)
    assert todo["title"] == "buy milk"
    assert todo["completed"] is False


def test_create_ignores_client_supplied_completed(client):
    r = client.post("/api/todos", json={"title": "x", "completed": True})
    # Decision (lead): POST ignores 'completed'; new todos are always completed=false.
    assert r.status_code == 201, r.text
    assert r.json()["completed"] is False
    assert client.get("/api/todos").json()[0]["completed"] is False


def test_create_strips_title(client):
    r = client.post("/api/todos", json={"title": "  padded title \t\n"})
    assert r.status_code == 201
    assert r.json()["title"] == "padded title"
    listed = client.get("/api/todos").json()
    assert listed[0]["title"] == "padded title"


def test_create_assigns_distinct_ids(create_todo):
    a = create_todo("a")
    b = create_todo("b")
    assert a["id"] != b["id"]
    assert b["id"] > a["id"]


@pytest.mark.parametrize(
    "body",
    [
        {"title": ""},
        {"title": "   "},
        {"title": "\t\n "},
        {},
        {"title": None},
        {"other": "x"},
    ],
    ids=["empty", "spaces", "whitespace-mix", "missing", "null", "wrong-key"],
)
def test_create_invalid_title_returns_422(client, body):
    r = client.post("/api/todos", json=body)
    assert r.status_code == 422, r.text
    assert client.get("/api/todos").json() == []


def test_create_title_at_max_length_200_ok(client):
    title = "x" * 200
    r = client.post("/api/todos", json={"title": title})
    assert r.status_code == 201, r.text
    assert r.json()["title"] == title


def test_create_title_over_max_length_returns_422(client):
    r = client.post("/api/todos", json={"title": "x" * 201})
    assert r.status_code == 422, r.text
    assert client.get("/api/todos").json() == []


def test_create_non_json_body_rejected(client):
    r = client.post(
        "/api/todos", content=b"not json", headers={"content-type": "application/json"}
    )
    assert r.status_code == 422


def test_create_unicode_title_round_trips(client):
    r = client.post("/api/todos", json={"title": "café ☕ 日本"})
    assert r.status_code == 201
    assert client.get("/api/todos").json()[0]["title"] == "café ☕ 日本"


# ---------- PATCH /api/todos/{id} ----------

def test_patch_completed(client, create_todo):
    t = create_todo("task")
    r = client.patch(f"/api/todos/{t['id']}", json={"completed": True})
    assert r.status_code == 200
    body = r.json()
    assert_todo_shape(body)
    assert body["completed"] is True
    assert body["title"] == "task"
    assert body["id"] == t["id"]
    assert body["created_at"] == t["created_at"]
    # And back again
    r = client.patch(f"/api/todos/{t['id']}", json={"completed": False})
    assert r.status_code == 200
    assert r.json()["completed"] is False


def test_patch_title_only_keeps_completed(client, create_todo):
    t = create_todo("old")
    client.patch(f"/api/todos/{t['id']}", json={"completed": True})
    r = client.patch(f"/api/todos/{t['id']}", json={"title": "new"})
    assert r.status_code == 200
    assert r.json()["title"] == "new"
    assert r.json()["completed"] is True


def test_patch_both_fields(client, create_todo):
    t = create_todo("old")
    r = client.patch(f"/api/todos/{t['id']}", json={"title": "new", "completed": True})
    assert r.status_code == 200
    assert r.json()["title"] == "new"
    assert r.json()["completed"] is True


def test_patch_is_persisted(client, create_todo):
    t = create_todo("old")
    client.patch(f"/api/todos/{t['id']}", json={"title": "new", "completed": True})
    listed = client.get("/api/todos").json()
    assert listed[0]["title"] == "new"
    assert listed[0]["completed"] is True


def test_patch_only_affects_target(client, create_todo):
    a = create_todo("a")
    b = create_todo("b")
    client.patch(f"/api/todos/{a['id']}", json={"title": "A", "completed": True})
    listed = {t["id"]: t for t in client.get("/api/todos").json()}
    assert listed[b["id"]] == b


def test_patch_strips_title(client, create_todo):
    t = create_todo("old")
    r = client.patch(f"/api/todos/{t['id']}", json={"title": "  new  "})
    assert r.status_code == 200
    assert r.json()["title"] == "new"


@pytest.mark.parametrize(
    "title", ["", "   ", "\t\n", "x" * 201, None],
    ids=["empty", "spaces", "whitespace-mix", "too-long", "null"],
)
def test_patch_invalid_title_returns_422_and_does_not_change(client, create_todo, title):
    t = create_todo("keep me")
    r = client.patch(f"/api/todos/{t['id']}", json={"title": title})
    assert r.status_code == 422, r.text
    assert client.get("/api/todos").json() == [t]


def test_patch_title_at_max_length_200_ok(client, create_todo):
    t = create_todo("short")
    r = client.patch(f"/api/todos/{t['id']}", json={"title": "y" * 200})
    assert r.status_code == 200
    assert r.json()["title"] == "y" * 200


def test_patch_unknown_id_returns_404(client, create_todo):
    create_todo("exists")
    r = client.patch("/api/todos/99999", json={"completed": True})
    assert r.status_code == 404


def test_patch_deleted_id_returns_404(client, create_todo):
    t = create_todo("gone")
    assert client.delete(f"/api/todos/{t['id']}").status_code == 204
    r = client.patch(f"/api/todos/{t['id']}", json={"completed": True})
    assert r.status_code == 404


# ---------- DELETE /api/todos/{id} ----------

def test_delete_returns_204_and_removes(client, create_todo):
    a = create_todo("a")
    b = create_todo("b")
    r = client.delete(f"/api/todos/{a['id']}")
    assert r.status_code == 204
    assert r.content == b""
    assert client.get("/api/todos").json() == [b]


def test_delete_unknown_id_returns_404(client):
    r = client.delete("/api/todos/99999")
    assert r.status_code == 404


def test_delete_twice_returns_404_second_time(client, create_todo):
    t = create_todo("once")
    assert client.delete(f"/api/todos/{t['id']}").status_code == 204
    assert client.delete(f"/api/todos/{t['id']}").status_code == 404


def test_ids_not_reused_after_delete_of_last(client, create_todo):
    a = create_todo("a")
    b = create_todo("b")
    client.delete(f"/api/todos/{b['id']}")
    c = create_todo("c")
    assert c["id"] != a["id"]
    # Ordering still ascending by id
    ids = [t["id"] for t in client.get("/api/todos").json()]
    assert ids == sorted(ids)


# ---------- Persistence ----------

def test_persists_across_app_instances_same_db(make_client, db_path):
    c1 = make_client(db_path)
    created = c1.post("/api/todos", json={"title": "durable"}).json()
    c1.patch(f"/api/todos/{created['id']}", json={"completed": True})

    c2 = make_client(db_path)
    listed = c2.get("/api/todos").json()
    assert len(listed) == 1
    assert listed[0]["id"] == created["id"]
    assert listed[0]["title"] == "durable"
    assert listed[0]["completed"] is True
    assert listed[0]["created_at"] == created["created_at"]


def test_separate_db_files_are_isolated(make_client, tmp_path):
    c1 = make_client(tmp_path / "one.db")
    c2 = make_client(tmp_path / "two.db")
    c1.post("/api/todos", json={"title": "only in one"})
    assert c2.get("/api/todos").json() == []


def test_db_file_created_at_given_path(make_client, tmp_path):
    path = tmp_path / "sub_new.db"
    c = make_client(path)
    c.post("/api/todos", json={"title": "x"})
    assert path.exists()


# ---------- Frontend serving ----------

def test_root_serves_html(client):
    r = client.get("/")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/html")
    text = r.text.lower()
    assert "<html" in text or "<!doctype html" in text


def test_static_app_js_served(client):
    r = client.get("/static/app.js")
    assert r.status_code == 200
    assert "javascript" in r.headers["content-type"]
    assert r.text.strip() != ""


def test_index_references_app_js(client):
    # index.html must load the script that the /static mount serves.
    assert "static/app.js" in client.get("/").text


def test_static_missing_file_404(client):
    assert client.get("/static/does-not-exist.js").status_code == 404


# ---------- Module-level app ----------

def test_module_level_app_exists():
    import todo.app as mod
    from fastapi import FastAPI

    assert isinstance(mod.app, FastAPI)
