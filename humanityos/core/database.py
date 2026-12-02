from __future__ import annotations


import hashlib
import hmac
import secrets
import sqlite3
from dataclasses import dataclass
from pathlib import Path


from humanityos.core.paths import ensure_data_directory


PBKDF2_ROUNDS = 600_000




@dataclass(frozen=True)
class Profile:
   profile_id: int
   username: str




class ClosingConnection(sqlite3.Connection):
   def __exit__(self, exc_type, exc_value, traceback):
       try:
           return super().__exit__(exc_type, exc_value, traceback)
       finally:
           self.close()




class Database:
   def __init__(self, path: Path | None = None):
       self.path = path or ensure_data_directory() / "humanity.db"
       self.path.parent.mkdir(parents=True, exist_ok=True)
       self._initialize()


   def connect(self) -> sqlite3.Connection:
       connection = sqlite3.connect(self.path, factory=ClosingConnection)
       connection.row_factory = sqlite3.Row
       connection.execute("PRAGMA foreign_keys = ON")
       return connection


   def _initialize(self) -> None:
       with self.connect() as connection:
           connection.executescript(
               """
               CREATE TABLE IF NOT EXISTS profiles (
                   id INTEGER PRIMARY KEY,
                   username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                   salt BLOB NOT NULL,
                   password_hash BLOB NOT NULL,
                   created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
               );
               CREATE TABLE IF NOT EXISTS preferences (
                   profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
                   key TEXT NOT NULL,
                   value TEXT NOT NULL,
                   PRIMARY KEY (profile_id, key)
               );
               CREATE TABLE IF NOT EXISTS notifications (
                   id INTEGER PRIMARY KEY,
                   profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
                   title TEXT NOT NULL,
                   message TEXT NOT NULL,
                   created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                   read INTEGER NOT NULL DEFAULT 0
               );
               CREATE TABLE IF NOT EXISTS calendar_events (
                   id INTEGER PRIMARY KEY,
                   profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
                   title TEXT NOT NULL,
                   event_date TEXT NOT NULL,
                   details TEXT NOT NULL DEFAULT ''
               );
               CREATE TABLE IF NOT EXISTS browser_bookmarks (
                   profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
                   url TEXT NOT NULL,
                   title TEXT NOT NULL,
                   created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                   PRIMARY KEY (profile_id, url)
               );
               CREATE TABLE IF NOT EXISTS browser_history (
                   id INTEGER PRIMARY KEY,
                   profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
                   url TEXT NOT NULL,
                   title TEXT NOT NULL DEFAULT '',
                   visited_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
               );
               CREATE TABLE IF NOT EXISTS library_games (
                   id INTEGER PRIMARY KEY,
                   profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
                   name TEXT NOT NULL,
                   path TEXT NOT NULL,
                   category TEXT NOT NULL DEFAULT 'Games',
                   cover_path TEXT NOT NULL DEFAULT '',
                   last_played TEXT,
                   created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                   UNIQUE(profile_id, path)
               );
               CREATE TABLE IF NOT EXISTS sticky_notes (
                   id INTEGER PRIMARY KEY,
                   profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
                   title TEXT NOT NULL DEFAULT 'Untitled note',
                   body TEXT NOT NULL DEFAULT '',
                   updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
               );
               CREATE TABLE IF NOT EXISTS music_tracks (
                   id INTEGER PRIMARY KEY,
                   profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
                   path TEXT NOT NULL,
                   added_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                   UNIQUE(profile_id, path)
               );
               CREATE TABLE IF NOT EXISTS todo_items (
                   id INTEGER PRIMARY KEY,
                   profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
                   task TEXT NOT NULL,
                   completed INTEGER NOT NULL DEFAULT 0,
                   created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
               );
               """
           )
           game_columns = {
               str(row["name"])
               for row in connection.execute("PRAGMA table_info(library_games)")
           }
           for name, declaration in (
               ("category", "TEXT NOT NULL DEFAULT 'Games'"),
               ("cover_path", "TEXT NOT NULL DEFAULT ''"),
               ("last_played", "TEXT"),
           ):
               if name not in game_columns:
                   connection.execute(f"ALTER TABLE library_games ADD COLUMN {name} {declaration}")


   def profile_count(self) -> int:
       with self.connect() as connection:
           return int(connection.execute("SELECT COUNT(*) FROM profiles").fetchone()[0])


   def list_profiles(self) -> list[Profile]:
       with self.connect() as connection:
           rows = connection.execute(
               "SELECT id, username FROM profiles ORDER BY username COLLATE NOCASE"
           ).fetchall()
       return [Profile(int(row["id"]), str(row["username"])) for row in rows]


   def create_profile(self, username: str, password: str) -> Profile:
       username = username.strip()
       if not username or len(username) > 32 or any(ord(char) < 32 for char in username):
           raise ValueError("Profile name must be 1–32 printable characters.")
       if len(password) < 8:
           raise ValueError("Use a password with at least 8 characters.")
       salt = secrets.token_bytes(16)
       password_hash = hashlib.pbkdf2_hmac(
           "sha256", password.encode("utf-8"), salt, PBKDF2_ROUNDS
       )
       try:
           with self.connect() as connection:
               cursor = connection.execute(
                   "INSERT INTO profiles (username, salt, password_hash) VALUES (?, ?, ?)",
                   (username, salt, password_hash),
               )
               profile_id = int(cursor.lastrowid)
       except sqlite3.IntegrityError as error:
           raise ValueError("A profile with that name already exists.") from error
       return Profile(profile_id, username)


   def authenticate(self, username: str, password: str) -> Profile | None:
       with self.connect() as connection:
           row = connection.execute(
               "SELECT id, username, salt, password_hash FROM profiles WHERE username = ?",
               (username.strip(),),
           ).fetchone()
       if row is None:
           return None
       candidate = hashlib.pbkdf2_hmac(
           "sha256", password.encode("utf-8"), bytes(row["salt"]), PBKDF2_ROUNDS
       )
       if not hmac.compare_digest(candidate, bytes(row["password_hash"])):
           return None
       return Profile(int(row["id"]), str(row["username"]))


   def get_preferences(self, profile_id: int) -> dict[str, str]:
       values = {
           "theme": "dark",
           "accent": "#91a9c5",
           "wallpaper": "soft",
           "last_directory": str(Path.home()),
           "virtual_desktop_count": "1",
           "taskbar_apps": "explorer,browser,terminal,notes,calculator",
           "active_desktop": "0",
           "window_layout": "[]",
           "recent_apps": "",
           "weather_city": "",
       }
       with self.connect() as connection:
           rows = connection.execute(
               "SELECT key, value FROM preferences WHERE profile_id = ?",
               (profile_id,),
           ).fetchall()
       values.update({str(row["key"]): str(row["value"]) for row in rows})
       return values


   def save_preferences(self, profile_id: int, preferences: dict[str, str]) -> None:
       with self.connect() as connection:
           connection.executemany(
               """INSERT INTO preferences (profile_id, key, value) VALUES (?, ?, ?)
               ON CONFLICT(profile_id, key) DO UPDATE SET value = excluded.value""",
               [(profile_id, key, value) for key, value in preferences.items()],
           )


   def add_notification(self, profile_id: int, title: str, message: str) -> None:
       with self.connect() as connection:
           connection.execute(
               "INSERT INTO notifications (profile_id, title, message) VALUES (?, ?, ?)",
               (profile_id, title, message),
           )


   def notifications(self, profile_id: int, limit: int = 30) -> list[sqlite3.Row]:
       with self.connect() as connection:
           return connection.execute(
               """SELECT title, message, created_at FROM notifications
               WHERE profile_id = ? ORDER BY id DESC LIMIT ?""",
               (profile_id, limit),
           ).fetchall()


   def save_bookmark(self, profile_id: int, url: str, title: str) -> None:
       with self.connect() as connection:
           connection.execute(
               """INSERT INTO browser_bookmarks(profile_id, url, title) VALUES (?, ?, ?)
               ON CONFLICT(profile_id, url) DO UPDATE SET title = excluded.title""",
               (profile_id, url, title),
           )


   def bookmarks(self, profile_id: int) -> list[sqlite3.Row]:
       with self.connect() as connection:
           return connection.execute(
               "SELECT url, title FROM browser_bookmarks WHERE profile_id = ? ORDER BY title COLLATE NOCASE",
               (profile_id,),
           ).fetchall()


   def delete_bookmark(self, profile_id: int, url: str) -> None:
       with self.connect() as connection:
           connection.execute(
               "DELETE FROM browser_bookmarks WHERE profile_id = ? AND url = ?",
               (profile_id, url),
           )


   def record_visit(self, profile_id: int, url: str, title: str) -> None:
       if not url.startswith(("http://", "https://")):
           return
       with self.connect() as connection:
           connection.execute(
               "INSERT INTO browser_history(profile_id, url, title) VALUES (?, ?, ?)",
               (profile_id, url, title[:300]),
           )


   def history(self, profile_id: int, limit: int = 100) -> list[sqlite3.Row]:
       with self.connect() as connection:
           return connection.execute(
               """SELECT url, title, visited_at FROM browser_history
               WHERE profile_id = ? ORDER BY id DESC LIMIT ?""",
               (profile_id, limit),
           ).fetchall()


   def clear_history(self, profile_id: int) -> None:
       with self.connect() as connection:
           connection.execute("DELETE FROM browser_history WHERE profile_id = ?", (profile_id,))


   def add_library_game(
       self,
       profile_id: int,
       name: str,
       path: str,
       category: str = "Games",
       cover_path: str = "",
   ) -> None:
       with self.connect() as connection:
           connection.execute(
               """INSERT INTO library_games(profile_id, name, path, category, cover_path)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(profile_id, path) DO UPDATE SET
                   name = excluded.name, category = excluded.category, cover_path = excluded.cover_path""",
               (profile_id, name, path, category, cover_path),
           )


   def library_games(self, profile_id: int) -> list[sqlite3.Row]:
       with self.connect() as connection:
           return connection.execute(
               """SELECT id, name, path, category, cover_path, last_played FROM library_games
               WHERE profile_id = ? ORDER BY name COLLATE NOCASE""",
               (profile_id,),
           ).fetchall()


   def remove_library_game(self, profile_id: int, game_id: int) -> None:
       with self.connect() as connection:
           connection.execute(
               "DELETE FROM library_games WHERE profile_id = ? AND id = ?",
               (profile_id, game_id),
           )


   def mark_game_played(self, profile_id: int, game_id: int) -> None:
       with self.connect() as connection:
           connection.execute(
               """UPDATE library_games SET last_played = CURRENT_TIMESTAMP
               WHERE profile_id = ? AND id = ?""",
               (profile_id, game_id),
           )


   def create_sticky_note(self, profile_id: int, title: str = "Untitled note") -> int:
       with self.connect() as connection:
           cursor = connection.execute(
               "INSERT INTO sticky_notes(profile_id, title) VALUES (?, ?)",
               (profile_id, title),
           )
           return int(cursor.lastrowid)


   def sticky_notes(self, profile_id: int) -> list[sqlite3.Row]:
       with self.connect() as connection:
           return connection.execute(
               """SELECT id, title, body, updated_at FROM sticky_notes
               WHERE profile_id = ? ORDER BY updated_at DESC, id DESC""",
               (profile_id,),
           ).fetchall()


   def update_sticky_note(self, profile_id: int, note_id: int, title: str, body: str) -> None:
       with self.connect() as connection:
           connection.execute(
               """UPDATE sticky_notes SET title = ?, body = ?, updated_at = CURRENT_TIMESTAMP
               WHERE profile_id = ? AND id = ?""",
               (title[:120] or "Untitled note", body, profile_id, note_id),
           )


   def remove_sticky_note(self, profile_id: int, note_id: int) -> None:
       with self.connect() as connection:
           connection.execute(
               "DELETE FROM sticky_notes WHERE profile_id = ? AND id = ?",
               (profile_id, note_id),
           )


   def add_music_track(self, profile_id: int, path: str) -> None:
       with self.connect() as connection:
           connection.execute(
               "INSERT OR IGNORE INTO music_tracks(profile_id, path) VALUES (?, ?)",
               (profile_id, path),
           )


   def music_tracks(self, profile_id: int) -> list[sqlite3.Row]:
       with self.connect() as connection:
           return connection.execute(
               """SELECT id, path FROM music_tracks
               WHERE profile_id = ? ORDER BY added_at, id""",
               (profile_id,),
           ).fetchall()


   def remove_music_track(self, profile_id: int, track_id: int) -> None:
       with self.connect() as connection:
           connection.execute(
               "DELETE FROM music_tracks WHERE profile_id = ? AND id = ?",
               (profile_id, track_id),
           )


   def add_todo(self, profile_id: int, task: str) -> int:
       task = task.strip()
       if not task or len(task) > 500:
           raise ValueError("A task must contain 1–500 characters.")
       with self.connect() as connection:
           cursor = connection.execute(
               "INSERT INTO todo_items(profile_id, task) VALUES (?, ?)",
               (profile_id, task),
           )
           return int(cursor.lastrowid)


   def todo_items(self, profile_id: int) -> list[sqlite3.Row]:
       with self.connect() as connection:
           return connection.execute(
               """SELECT id, task, completed FROM todo_items
               WHERE profile_id = ? ORDER BY completed, id DESC""",
               (profile_id,),
           ).fetchall()


   def set_todo_completed(self, profile_id: int, todo_id: int, completed: bool) -> None:
       with self.connect() as connection:
           connection.execute(
               "UPDATE todo_items SET completed = ? WHERE profile_id = ? AND id = ?",
               (int(completed), profile_id, todo_id),
           )


   def remove_todo(self, profile_id: int, todo_id: int) -> None:
       with self.connect() as connection:
           connection.execute(
               "DELETE FROM todo_items WHERE profile_id = ? AND id = ?",
               (profile_id, todo_id),
           )
