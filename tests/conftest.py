import os
import tempfile

# Keep the module-level `app` (built at import with TODO_DB_PATH or ./todos.db)
# from writing a db file into the repo while tests run.
os.environ.setdefault(
    "TODO_DB_PATH", os.path.join(tempfile.mkdtemp(prefix="todo-tests-"), "module.db")
)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from todo.app import create_app  # noqa: E402


@pytest.fixture
def db_path(tmp_path):
    return tmp_path / "todos.db"


@pytest.fixture
def make_client(db_path):
    """Build a fresh app + client on a given db file (defaults to the test's temp db).

    The client is entered as a context manager so lifespan/startup hooks run.
    """
    clients = []

    def _make(path=None):
        app = create_app(str(path or db_path))
        client = TestClient(app)
        client.__enter__()
        clients.append(client)
        return client

    yield _make
    for c in clients:
        c.__exit__(None, None, None)


@pytest.fixture
def client(make_client):
    return make_client()


@pytest.fixture
def create_todo(client):
    def _create(title="buy milk"):
        r = client.post("/api/todos", json={"title": title})
        assert r.status_code == 201, r.text
        return r.json()

    return _create
