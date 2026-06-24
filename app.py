import os
import threading
from pathlib import Path

import scratchattach as sa
from flask import Flask, redirect, render_template_string, request, url_for
from scratchattach import Database


PROJECT_ID = "your project id"
SCRATCH_USERNAME = os.environ.get("SCRATCH_USERNAME", "your username")
SCRATCH_PASSWORD = os.environ.get("SCRATCH_PASSWORD", "your password")
DB_DIR = Path("databases")
DB_DIR.mkdir(exist_ok=True)

app = Flask(__name__)
state_lock = threading.Lock()
databases = {}
cloud_storage = None


def db_path(name: str) -> Path:
    return DB_DIR / f"{name}.json"


def load_database(name: str) -> Database:
    db = Database(name, json_file_path=str(db_path(name)), save_interval=10)
    databases[name] = db
    return db


def list_database_names():
    return sorted(databases.keys())


def ensure_default_database():
    if not databases:
        load_database("banned_players")


def start_cloud_backend():
    global cloud_storage

    ensure_default_database()

    session = sa.login(SCRATCH_USERNAME, SCRATCH_PASSWORD)
    cloud = session.connect_cloud(PROJECT_ID)
    storage = cloud.storage()

    with state_lock:
        for db in databases.values():
            storage.add_database(db)

    storage.remove_request("get")
    storage.remove_request("set")
    storage.remove_request("keys")
    storage.remove_request("database_names")

    @storage.request(name="get", thread=False)
    def guarded_get(db_name, key):
        with state_lock:
            db = databases.get(db_name)
        if db is None:
            return f"Error: Database {db_name} is not allowed"
        value = db.get(key)
        if value is None:
            return f"Error: Key {key} doesn't exist in database {db_name}"
        return value

    @storage.request(name="set", thread=False)
    def guarded_set(db_name, key, value):
        with state_lock:
            db = databases.get(db_name)
        if db is None:
            return f"Error: Database {db_name} is not allowed"
        db.set(key, value)
        return "OK"

    @storage.request(name="keys", thread=False)
    def guarded_keys(db_name):
        with state_lock:
            db = databases.get(db_name)
        if db is None:
            return f"Error: Database {db_name} is not allowed"
        return db.keys()

    @storage.request(name="database_names", thread=False)
    def guarded_database_names():
        with state_lock:
            return list_database_names()

    storage.start()
    cloud_storage = storage
    print(f"Cloud storage started for Scratch project {PROJECT_ID}.")


def start_background_services():
    thread = threading.Thread(target=start_cloud_backend, daemon=True)
    thread.start()


@app.get("/")
def index():
    selected = request.args.get("db")
    with state_lock:
        names = list_database_names()
        if not names:
            selected = None
        elif selected not in databases:
            selected = names[0]
        selected_db = databases.get(selected) if selected else None
        values = []
        if selected_db is not None:
            for key, value in sorted(selected_db.data.items()):
                values.append((key, value))

    return render_template_string(
        """
        <!doctype html>
        <html lang="en">
        <head>
          <meta charset="utf-8">
          <meta name="viewport" content="width=device-width, initial-scale=1">
          <title>Banned Players Dashboard</title>
          <style>
            :root { color-scheme: dark; --bg: #0b1020; --line: #24304f; --text: #e8ecff; --muted: #98a4c7; --accent: #7dd3fc; --accent-2: #a78bfa; }
            * { box-sizing: border-box; }
            body { margin: 0; font-family: Inter, system-ui, sans-serif; background: radial-gradient(circle at top, #172044, var(--bg) 50%); color: var(--text); }
            .wrap { max-width: 1200px; margin: 0 auto; padding: 32px 20px 48px; }
            .hero { display: flex; justify-content: space-between; gap: 16px; align-items: end; margin-bottom: 24px; }
            h1 { margin: 0; font-size: 36px; }
            .sub { color: var(--muted); margin-top: 8px; }
            .grid { display: grid; grid-template-columns: 320px 1fr; gap: 20px; }
            .card { background: rgba(255,255,255,.03); border: 1px solid var(--line); border-radius: 18px; padding: 18px; }
            h2 { margin: 0 0 12px; font-size: 18px; }
            .list { display: grid; gap: 10px; }
            a.db { display: block; padding: 12px 14px; border-radius: 12px; text-decoration: none; color: var(--text); border: 1px solid var(--line); background: rgba(255,255,255,.02); }
            a.db.active { border-color: var(--accent); }
            form { display: grid; gap: 10px; }
            input, button { border-radius: 12px; border: 1px solid var(--line); background: #0b1224; color: var(--text); padding: 11px 12px; font: inherit; }
            button { background: linear-gradient(135deg, var(--accent), var(--accent-2)); color: #09101f; font-weight: 700; cursor: pointer; border: 0; }
            .stack { display: grid; gap: 14px; }
            table { width: 100%; border-collapse: collapse; }
            th, td { text-align: left; padding: 12px; border-bottom: 1px solid var(--line); vertical-align: top; }
            th { color: var(--muted); font-size: 13px; text-transform: uppercase; letter-spacing: .08em; }
            .pill { display: inline-block; padding: 4px 10px; border-radius: 999px; background: rgba(125,211,252,.12); color: var(--accent); font-size: 12px; }
            .muted { color: var(--muted); }
            @media (max-width: 900px) { .grid { grid-template-columns: 1fr; } .hero { align-items: start; flex-direction: column; } }
          </style>
        </head>
        <body>
          <div class="wrap">
            <div class="hero">
              <div>
                <h1>Banned Players Dashboard</h1>
                <div class="sub">Manage banned-player databases and inspect keys.</div>
              </div>
              <div class="pill">{{ names|length }} database(s)</div>
            </div>
            <div class="grid">
              <div class="stack">
                <div class="card">
                  <h2>Banned Lists</h2>
                  <div class="list">
                    {% for name in names %}
                      <a class="db {% if name == selected %}active{% endif %}" href="{{ url_for('index') }}?db={{ name }}">{{ name }}</a>
                    {% endfor %}
                  </div>
                </div>
                <div class="card">
                  <h2>Add Ban List</h2>
                  <form method="post" action="{{ url_for('add_database') }}">
                    <input name="name" placeholder="e.g. banned_players" required>
                    <button type="submit">Create ban list</button>
                  </form>
                </div>
                <div class="card">
                  <h2>Delete Ban List</h2>
                  {% if selected %}
                  <form method="post" action="{{ url_for('delete_database') }}">
                    <input type="hidden" name="db" value="{{ selected }}">
                    <button type="submit">Delete selected ban list</button>
                  </form>
                  {% else %}
                  <p class="muted">Select a ban list to delete it.</p>
                  {% endif %}
                </div>
              </div>
              <div class="card">
                <h2>Banned Players{% if selected %} in <span class="pill">{{ selected }}</span>{% endif %}</h2>
                {% if selected_db is none %}
                  <p class="muted">No ban lists yet. Create one to get started.</p>
                {% elif values %}
                  <table>
                    <thead><tr><th>Key</th><th>Value</th><th>Action</th></tr></thead>
                    <tbody>
                      {% for key, value in values %}
                        <tr>
                          <td>{{ key }}</td>
                          <td>{{ value }}</td>
                          <td>
                            <form method="post" action="{{ url_for('delete_key') }}">
                              <input type="hidden" name="db" value="{{ selected }}">
                              <input type="hidden" name="key" value="{{ key }}">
                              <button type="submit">Delete</button>
                            </form>
                          </td>
                        </tr>
                      {% endfor %}
                    </tbody>
                  </table>
                {% else %}
                  <p class="muted">This ban list has no players yet.</p>
                {% endif %}
              </div>
            </div>
          </div>
        </body>
        </html>
        """,
        names=names,
        selected=selected,
        selected_db=selected_db,
        values=values,
    )


@app.post("/add-database")
def add_database():
    name = request.form.get("name", "").strip()
    if not name:
        return redirect(url_for("index"))
    with state_lock:
        if name not in databases:
            load_database(name)
            if cloud_storage is not None:
                cloud_storage.add_database(databases[name])
    return redirect(url_for("index", db=name))


@app.post("/delete-key")
def delete_key():
    db_name = request.form.get("db", "").strip()
    key = request.form.get("key", "").strip()
    with state_lock:
        db = databases.get(db_name)
        if db is not None and key in db.data:
            db.data.pop(key, None)
            db.save_to_json()
    return redirect(url_for("index", db=db_name))


@app.post("/delete-database")
def delete_database():
    db_name = request.form.get("db", "").strip()
    with state_lock:
        db = databases.pop(db_name, None)
        if db is not None:
            try:
                db_path(db_name).unlink()
            except FileNotFoundError:
                pass
    return redirect(url_for("index"))


if __name__ == "__main__":
    start_background_services()
    app.run(host="0.0.0.0", port=8000, debug=False)
