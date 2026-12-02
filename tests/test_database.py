from __future__ import annotations


import tempfile
import unittest
import sqlite3
from pathlib import Path


from humanityos.core.database import Database




class DatabaseTests(unittest.TestCase):
   def setUp(self):
       self.temporary_directory = tempfile.TemporaryDirectory()
       self.addCleanup(self.temporary_directory.cleanup)
       self.database = Database(Path(self.temporary_directory.name) / "humanity.db")


   def test_password_hash_authenticates_without_storing_plaintext(self):
       profile = self.database.create_profile("Ada", "correct horse battery")
       self.assertEqual(self.database.authenticate("Ada", "correct horse battery"), profile)
       self.assertIsNone(self.database.authenticate("Ada", "not the password"))
       with self.database.connect() as connection:
           row = connection.execute(
               "SELECT salt, password_hash FROM profiles WHERE id = ?", (profile.profile_id,)
           ).fetchone()
       self.assertNotEqual(bytes(row["password_hash"]), b"correct horse battery")
       self.assertNotEqual(bytes(row["salt"]), b"")


   def test_rejects_short_passwords_and_duplicate_names(self):
       with self.assertRaises(ValueError):
           self.database.create_profile("Ada", "short")
       self.database.create_profile("Ada", "a longer password")
       with self.assertRaises(ValueError):
           self.database.create_profile("ada", "another longer password")


   def test_preferences_are_isolated_by_profile(self):
       first = self.database.create_profile("Ada", "a longer password")
       second = self.database.create_profile("Lin", "another password")
       self.database.save_preferences(first.profile_id, {"theme": "light"})
       self.assertEqual(self.database.get_preferences(first.profile_id)["theme"], "light")
       self.assertEqual(self.database.get_preferences(second.profile_id)["theme"], "dark")


   def test_calendar_and_notifications_are_profile_scoped(self):
       first = self.database.create_profile("Ada", "a longer password")
       second = self.database.create_profile("Lin", "another password")
       with self.database.connect() as connection:
           connection.execute(
               "INSERT INTO calendar_events(profile_id, title, event_date) VALUES (?, ?, ?)",
               (first.profile_id, "Meeting", "2026-12-02"),
           )
       self.database.add_notification(first.profile_id, "Saved", "A note was saved.")
       with self.database.connect() as connection:
           events = connection.execute(
               "SELECT title FROM calendar_events WHERE profile_id = ?", (second.profile_id,)
           ).fetchall()
       self.assertEqual(events, [])
       self.assertEqual(len(self.database.notifications(first.profile_id)), 1)
       self.assertEqual(self.database.notifications(second.profile_id), [])


   def test_bookmarks_and_history_are_profile_scoped(self):
       first = self.database.create_profile("Ada", "a longer password")
       second = self.database.create_profile("Lin", "another password")
       self.database.save_bookmark(first.profile_id, "https://example.com", "Example")
       self.database.record_visit(first.profile_id, "https://example.com", "Example")
       self.database.record_visit(first.profile_id, "file:///C:/Windows", "Not stored")
       self.assertEqual(self.database.bookmarks(first.profile_id)[0]["title"], "Example")
       self.assertEqual(len(self.database.history(first.profile_id)), 1)
       self.assertEqual(self.database.history(second.profile_id), [])
       self.database.clear_history(first.profile_id)
       self.assertEqual(self.database.history(first.profile_id), [])


   def test_game_library_and_todos_are_profile_scoped(self):
       first = self.database.create_profile("Ada", "a longer password")
       second = self.database.create_profile("Lin", "another password")
       self.database.add_library_game(first.profile_id, "Example Game", r"C:\Games\game.exe")
       games = self.database.library_games(first.profile_id)
       self.assertEqual((games[0]["name"], games[0]["path"]), ("Example Game", r"C:\Games\game.exe"))
       self.database.add_library_game(first.profile_id, "Renamed Game", r"C:\Games\game.exe")
       self.assertEqual(self.database.library_games(first.profile_id)[0]["name"], "Renamed Game")
       self.database.remove_library_game(first.profile_id, int(games[0]["id"]))
       self.assertEqual(self.database.library_games(first.profile_id), [])
       task_id = self.database.add_todo(first.profile_id, "Test persistence")
       self.database.set_todo_completed(first.profile_id, task_id, True)
       self.assertEqual(self.database.todo_items(first.profile_id)[0]["completed"], 1)
       self.assertEqual(self.database.todo_items(second.profile_id), [])
       self.database.remove_todo(first.profile_id, task_id)
       with self.assertRaises(ValueError):
           self.database.add_todo(first.profile_id, " ")


   def test_game_metadata_sticky_notes_and_music_are_profile_scoped(self):
       first = self.database.create_profile("Ada", "a longer password")
       second = self.database.create_profile("Lin", "another password")
       self.database.add_library_game(
           first.profile_id, "Example Game", r"C:\Games\game.exe", "Puzzle", r"C:\covers\game.png"
       )
       game = self.database.library_games(first.profile_id)[0]
       self.assertEqual((game["category"], game["cover_path"]), ("Puzzle", r"C:\covers\game.png"))
       self.database.mark_game_played(first.profile_id, int(game["id"]))
       self.assertIsNotNone(self.database.library_games(first.profile_id)[0]["last_played"])
       self.assertEqual(self.database.library_games(second.profile_id), [])


       note_id = self.database.create_sticky_note(first.profile_id, "Idea")
       self.database.update_sticky_note(first.profile_id, note_id, "Idea", "Remember this.")
       note = self.database.sticky_notes(first.profile_id)[0]
       self.assertEqual((note["title"], note["body"]), ("Idea", "Remember this."))
       self.assertEqual(self.database.sticky_notes(second.profile_id), [])
       self.database.remove_sticky_note(first.profile_id, note_id)
       self.assertEqual(self.database.sticky_notes(first.profile_id), [])


       self.database.add_music_track(first.profile_id, r"C:\Music\song.mp3")
       self.database.add_music_track(first.profile_id, r"C:\Music\song.mp3")
       self.assertEqual(len(self.database.music_tracks(first.profile_id)), 1)
       self.assertEqual(self.database.music_tracks(second.profile_id), [])


   def test_existing_game_table_receives_metadata_migration(self):
       database_path = Path(self.temporary_directory.name) / "legacy.db"
       connection = sqlite3.connect(database_path)
       try:
           connection.execute(
               """CREATE TABLE library_games (
                   id INTEGER PRIMARY KEY,
                   profile_id INTEGER NOT NULL,
                   name TEXT NOT NULL,
                   path TEXT NOT NULL,
                   created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                   UNIQUE(profile_id, path)
               )"""
           )
           connection.commit()
       finally:
           connection.close()
       Database(database_path)
       connection = sqlite3.connect(database_path)
       try:
           columns = {
               row[1] for row in connection.execute("PRAGMA table_info(library_games)")
           }
       finally:
           connection.close()
       self.assertTrue({"category", "cover_path", "last_played"}.issubset(columns))




if __name__ == "__main__":
   unittest.main()
