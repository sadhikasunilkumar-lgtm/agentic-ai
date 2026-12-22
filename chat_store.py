from pathlib import Path
import os
import sqlite3
import json
import time
from contextlib import closing
from uuid import uuid4

folder = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "SadhikaAI"
folder.mkdir(exist_ok=True)
db = folder / "chats.sqlite3"


def load_chats():
    with closing(sqlite3.connect(db)) as conn, conn:
        conn.execute("CREATE TABLE IF NOT EXISTS chats (id TEXT PRIMARY KEY, updated INTEGER, messages TEXT)")
        if not conn.execute("PRAGMA user_version").fetchone()[0]:
            source = Path(__file__).with_name("memory.json")
            if source.exists():
                old = json.loads(source.read_text(encoding="utf-8-sig"))
                messages = []
                for turn in old:
                    role = "user" if turn.get("role") == "user" else "assistant"
                    text = "\n".join(part["text"] for part in turn.get("parts", [])
                                     if part.get("text") and not part.get("thought"))
                    if text:
                        messages.append((role, text))
                if messages:
                    conn.execute("INSERT OR IGNORE INTO chats VALUES(?,?,?)",
                                 ("previous", 0, json.dumps(messages)))
            conn.execute("PRAGMA user_version=1")
        return {key: json.loads(text) for key, text in
                conn.execute("SELECT id,messages FROM chats ORDER BY updated DESC")}


def save_chat(key, messages):
    with closing(sqlite3.connect(db)) as conn, conn:
        conn.execute("INSERT OR REPLACE INTO chats VALUES(?,?,?)",
                     (key, time.time_ns(), json.dumps(messages, ensure_ascii=False)))


def remove_chat(key):
    with closing(sqlite3.connect(db)) as conn, conn:
        conn.execute("DELETE FROM chats WHERE id=?", (key,))
