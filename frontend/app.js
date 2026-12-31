"use strict";

(function () {
  const API = "/api/todos";
  const MAX_TITLE = 200;

  const state = {
    todos: [],
    filter: "all",
    loading: true,
    editingId: null,
  };

  const els = {};

  // ---------- API ----------

  async function request(method, url, body) {
    const opts = { method, headers: { Accept: "application/json" } };
    if (body !== undefined) {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(body);
    }
    let res;
    try {
      res = await fetch(url, opts);
    } catch (err) {
      throw new Error("Could not reach the server. Check your connection and try again.");
    }
    if (!res.ok) {
      throw new Error(await errorMessage(res));
    }
    if (res.status === 204) return null;
    return res.json();
  }

  async function errorMessage(res) {
    let detail = "";
    try {
      const data = await res.json();
      if (typeof data.detail === "string") {
        detail = data.detail;
      } else if (Array.isArray(data.detail) && data.detail.length) {
        detail = data.detail.map((d) => d.msg || String(d)).join("; ");
      }
    } catch (_) {
      /* non-JSON body */
    }
    if (res.status === 404) return "That todo no longer exists. The list has been refreshed.";
    if (res.status === 401 || res.status === 403) return "You are not allowed to do that.";
    if (res.status === 422) return detail ? "Invalid todo: " + detail : "Invalid todo.";
    return (detail || "Request failed") + " (HTTP " + res.status + ")";
  }

  const api = {
    list: () => request("GET", API),
    create: (title) => request("POST", API, { title }),
    update: (id, fields) => request("PATCH", API + "/" + encodeURIComponent(id), fields),
    remove: (id) => request("DELETE", API + "/" + encodeURIComponent(id)),
  };

  // ---------- Errors ----------

  function showError(message) {
    els.errorText.textContent = message;
    els.error.hidden = false;
  }

  function clearError() {
    els.error.hidden = true;
    els.errorText.textContent = "";
  }

  async function run(action, { refreshOn404 = true, keepError = false } = {}) {
    try {
      if (!keepError) clearError();
      return await action();
    } catch (err) {
      showError(err.message || String(err));
      if (refreshOn404 && /no longer exists|not found/i.test(err.message || "")) {
        load(true);
      }
      return undefined;
    }
  }

  // ---------- Validation ----------

  function validateTitle(raw) {
    const title = (raw || "").trim();
    if (!title) return { error: "Please enter a todo title." };
    if (title.length > MAX_TITLE) return { error: "Titles can be at most " + MAX_TITLE + " characters." };
    return { title };
  }

  // ---------- Actions ----------

  async function load(quiet) {
    if (!quiet) {
      state.loading = true;
      render();
    }
    // A quiet reload follows a failed action; keep that action's error visible.
    const todos = await run(() => api.list(), { refreshOn404: false, keepError: !!quiet });
    state.loading = false;
    if (Array.isArray(todos)) state.todos = todos;
    render();
  }

  async function addTodo(raw) {
    const v = validateTitle(raw);
    if (v.error) {
      showError(v.error);
      els.input.focus();
      return false;
    }
    const todo = await run(() => api.create(v.title));
    if (!todo) return false;
    state.todos.push(todo);
    render();
    return true;
  }

  async function toggleTodo(id, completed) {
    const updated = await run(() => api.update(id, { completed }));
    if (updated) replaceTodo(updated);
    render();
  }

  async function saveTitle(id, raw) {
    const todo = findTodo(id);
    const v = validateTitle(raw);
    if (v.error) {
      showError(v.error);
      return false;
    }
    if (todo && todo.title === v.title) return true;
    const updated = await run(() => api.update(id, { title: v.title }));
    if (!updated) return false;
    replaceTodo(updated);
    return true;
  }

  async function deleteTodo(id) {
    const ok = await run(() => api.remove(id).then(() => true));
    if (ok) state.todos = state.todos.filter((t) => t.id !== id);
    render();
    if (ok) focusAfterRemoval();
  }

  async function clearCompleted() {
    const done = state.todos.filter((t) => t.completed);
    if (!done.length) return;
    els.clearBtn.disabled = true;
    clearError();
    const results = await Promise.allSettled(done.map((t) => api.remove(t.id)));
    const failed = [];
    results.forEach((r, i) => {
      if (r.status === "fulfilled") {
        state.todos = state.todos.filter((t) => t.id !== done[i].id);
      } else {
        failed.push(r.reason);
      }
    });
    render();
    if (failed.length) {
      showError("Could not clear " + failed.length + " completed todo(s): " + (failed[0].message || failed[0]));
    }
    focusAfterRemoval();
  }

  function findTodo(id) {
    return state.todos.find((t) => t.id === id);
  }

  function replaceTodo(updated) {
    const i = state.todos.findIndex((t) => t.id === updated.id);
    if (i !== -1) state.todos[i] = updated;
  }

  function focusAfterRemoval() {
    const first = els.list.querySelector(".todo__toggle");
    (first || els.input).focus();
  }

  // ---------- Rendering ----------

  function visibleTodos() {
    if (state.filter === "active") return state.todos.filter((t) => !t.completed);
    if (state.filter === "completed") return state.todos.filter((t) => t.completed);
    return state.todos;
  }

  function render() {
    const visible = visibleTodos();

    els.list.replaceChildren(...visible.map(renderItem));
    els.list.setAttribute("aria-busy", state.loading ? "true" : "false");

    let status = "";
    if (state.loading) status = "Loading…";
    else if (!state.todos.length) status = "Nothing to do yet. Add your first todo above.";
    else if (!visible.length) status = state.filter === "active" ? "No active todos." : "No completed todos.";
    els.status.textContent = status;
    els.status.hidden = !status;

    const left = state.todos.filter((t) => !t.completed).length;
    const completed = state.todos.length - left;
    els.count.textContent = left + (left === 1 ? " item" : " items") + " left";
    els.footer.hidden = state.loading || state.todos.length === 0;
    els.clearBtn.hidden = completed === 0;
    els.clearBtn.disabled = false;

    els.filters.forEach((btn) => {
      btn.setAttribute("aria-pressed", btn.dataset.filter === state.filter ? "true" : "false");
    });
  }

  function renderItem(todo) {
    const li = document.createElement("li");
    li.className = "todo" + (todo.completed ? " todo--completed" : "");
    li.dataset.id = String(todo.id);

    if (state.editingId === todo.id) {
      li.classList.add("todo--editing");
      li.appendChild(renderEditor(todo));
      return li;
    }

    const checkboxId = "todo-toggle-" + todo.id;
    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.id = checkboxId;
    checkbox.className = "todo__toggle";
    checkbox.checked = !!todo.completed;
    checkbox.setAttribute("aria-label", (todo.completed ? "Mark as not done: " : "Mark as done: ") + todo.title);
    checkbox.addEventListener("change", () => {
      checkbox.disabled = true;
      toggleTodo(todo.id, checkbox.checked).then(() => focusItem(todo.id, ".todo__toggle"));
    });

    const label = document.createElement("label");
    label.className = "todo__title";
    label.htmlFor = checkboxId;
    label.textContent = todo.title;
    label.title = "Double-click to edit";
    label.addEventListener("dblclick", (e) => {
      e.preventDefault();
      startEditing(todo.id);
    });

    const actions = document.createElement("div");
    actions.className = "todo__actions";

    const editBtn = document.createElement("button");
    editBtn.type = "button";
    editBtn.className = "btn btn--icon todo__edit";
    editBtn.setAttribute("aria-label", "Edit: " + todo.title);
    editBtn.innerHTML = '<span aria-hidden="true">✎</span>';
    editBtn.addEventListener("click", () => startEditing(todo.id));

    const delBtn = document.createElement("button");
    delBtn.type = "button";
    delBtn.className = "btn btn--icon btn--danger todo__delete";
    delBtn.setAttribute("aria-label", "Delete: " + todo.title);
    delBtn.innerHTML = '<span aria-hidden="true">×</span>';
    delBtn.addEventListener("click", () => {
      delBtn.disabled = true;
      deleteTodo(todo.id);
    });

    actions.append(editBtn, delBtn);
    li.append(checkbox, label, actions);
    return li;
  }

  function renderEditor(todo) {
    const form = document.createElement("form");
    form.className = "todo__editor";
    form.noValidate = true;

    const inputId = "todo-edit-" + todo.id;
    const label = document.createElement("label");
    label.className = "visually-hidden";
    label.htmlFor = inputId;
    label.textContent = "Edit todo title";

    const input = document.createElement("input");
    input.type = "text";
    input.id = inputId;
    input.className = "todo__edit-input";
    input.value = todo.title;
    input.maxLength = MAX_TITLE;
    input.autocomplete = "off";
    input.setAttribute("aria-describedby", "edit-hint");

    const hint = document.createElement("span");
    hint.id = "edit-hint";
    hint.className = "visually-hidden";
    hint.textContent = "Press Enter to save, Escape to cancel.";

    const save = document.createElement("button");
    save.type = "submit";
    save.className = "btn btn--primary btn--small";
    save.textContent = "Save";
    save.setAttribute("aria-label", "Save title");

    const cancel = document.createElement("button");
    cancel.type = "button";
    cancel.className = "btn btn--small";
    cancel.textContent = "Cancel";
    cancel.setAttribute("aria-label", "Cancel editing");

    let busy = false;
    const commit = async () => {
      if (busy) return;
      busy = true;
      const ok = await saveTitle(todo.id, input.value);
      busy = false;
      if (ok) stopEditing(todo.id);
      else input.focus();
    };

    form.addEventListener("submit", (e) => {
      e.preventDefault();
      commit();
    });
    input.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        e.preventDefault();
        clearError();
        stopEditing(todo.id);
      }
    });
    cancel.addEventListener("click", () => {
      clearError();
      stopEditing(todo.id);
    });

    form.append(label, input, hint, save, cancel);
    // Focus after the element is attached.
    requestAnimationFrame(() => {
      input.focus();
      input.setSelectionRange(input.value.length, input.value.length);
    });
    return form;
  }

  function startEditing(id) {
    state.editingId = id;
    render();
  }

  function stopEditing(id) {
    state.editingId = null;
    render();
    focusItem(id, ".todo__edit");
  }

  function focusItem(id, selector) {
    const li = els.list.querySelector('li[data-id="' + String(id) + '"]');
    const target = li && li.querySelector(selector);
    if (target) target.focus();
  }

  // ---------- Init ----------

  function init() {
    els.form = document.getElementById("new-todo-form");
    els.input = document.getElementById("new-todo-input");
    els.error = document.getElementById("error");
    els.errorText = document.getElementById("error-text");
    els.errorDismiss = document.getElementById("error-dismiss");
    els.status = document.getElementById("status");
    els.list = document.getElementById("todo-list");
    els.footer = document.getElementById("footer");
    els.count = document.getElementById("count");
    els.clearBtn = document.getElementById("clear-completed");
    els.filters = Array.from(document.querySelectorAll(".filter"));

    els.form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const submit = els.form.querySelector('button[type="submit"]');
      submit.disabled = true;
      const ok = await addTodo(els.input.value);
      submit.disabled = false;
      if (ok) els.input.value = "";
      els.input.focus();
    });

    els.errorDismiss.addEventListener("click", () => {
      clearError();
      els.input.focus();
    });

    els.filters.forEach((btn) => {
      btn.addEventListener("click", () => {
        state.filter = btn.dataset.filter;
        state.editingId = null;
        render();
      });
    });

    els.clearBtn.addEventListener("click", clearCompleted);

    load();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
