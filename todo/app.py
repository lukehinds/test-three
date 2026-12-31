"""FastAPI application for the todo app.

Use create_app(db_path) in tests; uvicorn uses the module-level `app`
(SQLite path from env TODO_DB_PATH, default ./todos.db).
"""

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .db import TodoStore
from .models import Todo, TodoCreate, TodoUpdate

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


def create_app(db_path: str, frontend_dir: Path = FRONTEND_DIR) -> FastAPI:
    store = TodoStore(db_path)
    app = FastAPI(title="Todo API")
    app.state.store = store

    @app.get("/api/todos", response_model=list[Todo])
    def list_todos() -> list[dict]:
        return store.list()

    @app.post("/api/todos", response_model=Todo, status_code=201)
    def create_todo(body: TodoCreate) -> dict:
        return store.create(body.title)

    @app.patch("/api/todos/{todo_id}", response_model=Todo)
    def update_todo(todo_id: int, body: TodoUpdate) -> dict:
        todo = store.update(todo_id, title=body.title, completed=body.completed)
        if todo is None:
            raise HTTPException(status_code=404, detail="Todo not found")
        return todo

    @app.delete("/api/todos/{todo_id}", status_code=204)
    def delete_todo(todo_id: int) -> Response:
        if not store.delete(todo_id):
            raise HTTPException(status_code=404, detail="Todo not found")
        return Response(status_code=204)

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        index_file = frontend_dir / "index.html"
        if not index_file.is_file():
            raise HTTPException(status_code=404, detail="Frontend not found")
        return FileResponse(index_file)

    # check_dir=False so the API still starts if frontend/ is absent.
    app.mount("/static", StaticFiles(directory=frontend_dir, check_dir=False), name="static")

    return app


app = create_app(os.environ.get("TODO_DB_PATH", "./todos.db"))
