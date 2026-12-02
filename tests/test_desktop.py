from __future__ import annotations


import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QApplication, QLabel


from humanityos.core.database import Database
from humanityos.ui.desktop import HumanityDesktop




class DesktopTests(unittest.TestCase):
   @classmethod
   def setUpClass(cls):
       cls.application = QApplication.instance() or QApplication([])


   def setUp(self):
       self.temporary_directory = tempfile.TemporaryDirectory()
       self.addCleanup(self.temporary_directory.cleanup)
       self.database = Database(Path(self.temporary_directory.name) / "humanity.db")
       self.profile = self.database.create_profile("Ada", "correct horse battery")
       self.desktop = HumanityDesktop(self.database, self.profile)
       self.desktop.show()
       self.application.processEvents()
       self.addCleanup(self.desktop.close)


   def test_window_switching_virtual_desktops_and_personalization(self):
       self.assertTrue(self.desktop.open_app("calculator"))
       self.desktop.add_virtual_desktop()
       self.assertEqual(self.desktop.workspaces.count(), 2)
       self.assertTrue(self.desktop.open_app("notes"))
       self.assertEqual(len(self.desktop.open_windows), 2)
       calculator_key = next(
           key
           for key, window in self.desktop.open_windows.items()
           if window.app_id == "calculator"
       )
       self.desktop.activate_window(calculator_key)
       self.assertEqual(self.desktop.workspaces.currentIndex(), 0)
       self.desktop.update_preferences(theme="light", accent="#00aacc")
       self.assertEqual(self.desktop.preferences["theme"], "light")
       self.assertEqual(self.database.get_preferences(self.profile.profile_id)["accent"], "#00aacc")


   def test_taskbar_pins_and_keyboard_shortcuts_are_profile_preferences(self):
       self.desktop.update_preferences(
           taskbar_apps="calculator,notes",
           **{"shortcut.start": "Alt+Space"},
       )
       self.assertEqual(self.desktop._taskbar_app_ids(), ["calculator", "notes"])
       self.assertEqual(self.desktop.shortcuts["start"].key().toString(), "Alt+Space")
       self.assertEqual(
           self.database.get_preferences(self.profile.profile_id)["taskbar_apps"],
           "calculator,notes",
       )
       self.desktop.set_app_enabled("notes", False)
       self.assertEqual(self.desktop._taskbar_app_ids(), ["calculator"])


   def test_settings_saves_custom_taskbar_pins_and_shortcuts(self):
       self.assertTrue(self.desktop.open_app("settings"))
       settings = next(
           window.app_widget
           for window in self.desktop.open_windows.values()
           if window.app_id == "settings"
       )
       for index in range(settings.pinned_apps.count()):
           settings.pinned_apps.item(index).setCheckState(Qt.CheckState.Unchecked)
       for index in range(settings.pinned_apps.count()):
           app_id = settings.pinned_apps.item(index).data(Qt.ItemDataRole.UserRole)
           if app_id in {"explorer", "browser"}:
               settings.pinned_apps.item(index).setCheckState(Qt.CheckState.Checked)
       settings.shortcut_edits["start"].setKeySequence(QKeySequence("Alt+Space"))
       settings.save_taskbar_configuration()
       self.assertEqual(self.desktop._taskbar_app_ids(), ["explorer", "browser"])
       self.assertEqual(self.desktop.shortcuts["start"].key().toString(), "Alt+Space")


   def test_application_window_exposes_visible_close_button_and_closes(self):
       self.assertTrue(self.desktop.open_app("calculator"))
       key, window = next(iter(self.desktop.open_windows.items()))
       self.assertEqual(window.close_button.text(), "×")
       self.assertTrue(window.close_button.isVisible())
       window.close_button.click()
       self.application.sendPostedEvents(None, QEvent.Type.DeferredDelete)
       self.application.processEvents()
       self.assertNotIn(key, self.desktop.open_windows)


   def test_library_and_new_builtin_apps_open(self):
       library_path = Path(self.temporary_directory.name) / "library"
       library_path.mkdir()
       with patch("humanityos.apps.library.ensure_library_directory", return_value=library_path):
           for app_id in (
               "library", "todo", "paint", "sticky_notes", "unit_converter", "music"
           ):
               with self.subTest(app_id=app_id):
                   self.assertTrue(self.desktop.open_app(app_id))
       self.assertEqual(
           {window.app_id for window in self.desktop.open_windows.values()},
           {"library", "todo", "paint", "sticky_notes", "unit_converter", "music"},
       )


   def test_session_restores_windows_geometry_and_active_desktop(self):
       self.assertTrue(self.desktop.open_app("calculator"))
       calculator = next(
           window for window in self.desktop.open_windows.values()
           if window.app_id == "calculator"
       )
       calculator.setGeometry(120, 90, 640, 420)
       self.desktop.add_virtual_desktop()
       self.assertTrue(self.desktop.open_app("notes"))
       self.desktop.save_session()


       restored = HumanityDesktop(self.database, self.profile)
       self.addCleanup(restored.close)
       restored.restore_session()
       self.application.processEvents()
       restored_apps = {
           window.app_id: (key, window)
           for key, window in restored.open_windows.items()
       }
       self.assertEqual(set(restored_apps), {"calculator", "notes"})
       self.assertEqual(restored.window_areas[restored_apps["notes"][0]], restored.virtual_areas[1])
       self.assertEqual(restored.workspaces.currentIndex(), 1)
       self.assertEqual(restored_apps["calculator"][1].width(), 640)


   def test_settings_backup_contains_preferences_only_and_rejects_unknown_fields(self):
       from humanityos.apps.settings import SettingsApp


       settings = SettingsApp(self.desktop)
       backup = {
           "format": "humanityos-settings",
           "version": 1,
           "preferences": settings._backup_preferences(),
       }
       imported = settings._validate_backup(backup)
       self.assertIn("theme", imported)
       self.assertNotIn("browser_history", imported)
       self.assertNotIn("password_hash", imported)
       backup["preferences"]["password_hash"] = "not exported"
       with self.assertRaises(ValueError):
           settings._validate_backup(backup)


   def test_game_categories_refresh_and_fall_back_when_removed(self):
       from humanityos.apps.library import LibraryApp


       library_path = Path(self.temporary_directory.name) / "library"
       library_path.mkdir()
       self.desktop.database.add_library_game(
           self.profile.profile_id, "Puzzle One", r"C:\Games\puzzle.exe", "Puzzle"
       )
       self.desktop.database.add_library_game(
           self.profile.profile_id, "Action One", r"C:\Games\action.exe", "Action"
       )
       with patch("humanityos.apps.library.ensure_library_directory", return_value=library_path):
           library = LibraryApp(self.desktop)
       library.game_category.setCurrentText("Puzzle")


       def game_labels():
           return [
               widget.text()
               for index in range(library.games_list.count())
               if (row := library.games_list.itemAt(index).layout()) is not None
               for column in range(row.count())
               if (widget := row.itemAt(column).widget()) is not None
               and isinstance(widget, QLabel)
           ]


       self.assertTrue(any("Puzzle One" in text for text in game_labels()))
       self.assertFalse(any("Action One" in text for text in game_labels()))
       game_id = next(
           int(game["id"])
           for game in self.desktop.database.library_games(self.profile.profile_id)
           if game["name"] == "Puzzle One"
       )
       self.desktop.database.remove_library_game(self.profile.profile_id, game_id)
       library.refresh_games()
       self.assertEqual(library.game_category.currentText(), "All categories")
       self.assertFalse(any("Puzzle One" in text for text in game_labels()))
       self.assertTrue(any("Action One" in text for text in game_labels()))


   def test_library_text_preview_displays_content(self):
       from humanityos.apps.library import LibraryApp


       library_path = Path(self.temporary_directory.name) / "library"
       library_path.mkdir()
       source = library_path / "readme.txt"
       source.write_text("A local preview.", encoding="utf-8")
       with patch("humanityos.apps.library.ensure_library_directory", return_value=library_path):
           library = LibraryApp(self.desktop)
       library.preview_file(source)
       self.assertIn("A local preview.", library.preview_details.text())


   def test_terminal_supports_multiple_shell_sessions_search_and_splits(self):
       self.assertTrue(self.desktop.open_app("terminal"))
       terminal = next(
           window.app_widget for window in self.desktop.open_windows.values()
           if window.app_id == "terminal"
       )
       self.assertEqual(terminal.shell_selector.count(), 2)
       first = terminal.current_session()
       first.input.setText("help")
       first.execute()
       self.assertIn("HUMANITYOS commands", first.output.toPlainText())
       terminal.new_tab()
       self.assertEqual(terminal.tabs.count(), 2)
       terminal.split(Qt.Orientation.Horizontal)
       self.assertEqual(len(terminal._sessions(terminal.tabs.currentWidget())), 2)
       terminal.toggle_search()
       self.assertTrue(terminal.current_session().find_row.isVisible())


   @unittest.skipUnless(os.name == "nt", "Native Windows shells are only available on Windows")
   def test_terminal_runs_a_native_windows_command(self):
       self.assertTrue(self.desktop.open_app("terminal"))
       terminal = next(
           window.app_widget for window in self.desktop.open_windows.values()
           if window.app_id == "terminal"
       )
       session = terminal.current_session()
       session.input.setText("echo HUMANITY_NATIVE_TERMINAL_OK")
       session.execute()
       deadline = time.monotonic() + 5
       while time.monotonic() < deadline:
           self.application.processEvents()
           if "HUMANITY_NATIVE_TERMINAL_OK" in session.output.toPlainText():
               break
           time.sleep(0.025)
       self.assertIn("HUMANITY_NATIVE_TERMINAL_OK", session.output.toPlainText())


   def test_control_panel_and_store_games_are_registered(self):
       self.assertIn("snake", {item[0] for item in self.desktop.store_catalog})
       self.assertIn("game_2048", {item[0] for item in self.desktop.store_catalog})
       self.assertIn("memory_match", {item[0] for item in self.desktop.store_catalog})
       for app_id in (
           "control_panel", "tor_browser", "snake", "game_2048", "tictactoe", "memory_match"
       ):
           with self.subTest(app_id=app_id):
               self.assertTrue(self.desktop.open_app(app_id))
       panel = next(
           window.app_widget for window in self.desktop.open_windows.values()
           if window.app_id == "control_panel"
       )
       self.assertEqual(panel.navigation.count(), 4)
       tor_launcher = next(
           window.app_widget for window in self.desktop.open_windows.values()
           if window.app_id == "tor_browser"
       )
       self.assertEqual(tor_launcher.port.count(), 2)




if __name__ == "__main__":
   unittest.main()
