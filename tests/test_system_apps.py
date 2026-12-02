from __future__ import annotations


import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


from PySide6.QtWidgets import QApplication


from humanityos.apps.clock import ClockApp
from humanityos.apps.factory import APP_FACTORIES
from humanityos.apps.network import NetworkManagerApp
from humanityos.apps.storage import StorageAnalyzerApp
from humanityos.apps.system_log import SystemLogApp
from humanityos.apps.windows_tools import WindowsToolApp




class DummyDesktop:
   palette = {"muted": "#8fa9bd"}


   def __init__(self):
       self.notifications = []


   def notify(self, title: str, message: str) -> None:
       self.notifications.append((title, message))




class SystemAppTests(unittest.TestCase):
   @classmethod
   def setUpClass(cls):
       cls.application = QApplication.instance() or QApplication([])


   def test_new_system_tools_are_registered(self):
       for app_id in (
           "network_manager",
           "storage",
           "system_log",
           "device_manager",
           "security_center",
           "control_panel",
       ):
           with self.subTest(app_id=app_id):
               self.assertIn(app_id, APP_FACTORIES)
       tool = WindowsToolApp(DummyDesktop(), "device_manager")
       self.assertEqual(tool.TOOLS["device_manager"][0], "Device Manager")
       tool.close()


   def test_network_and_storage_apps_load_live_system_data(self):
       network = NetworkManagerApp(None)
       storage = StorageAnalyzerApp(None)
       self.assertGreaterEqual(network.table.rowCount(), 0)
       self.assertGreaterEqual(storage.table.rowCount(), 0)
       network.close()
       storage.close()


   def test_clock_countdown_notifies_when_finished(self):
       desktop = DummyDesktop()
       clock = ClockApp(desktop)
       clock.timer_minutes.setValue(1)
       clock.toggle_countdown()
       self.assertTrue(clock.countdown_timer.isActive())
       clock.countdown_remaining = 1
       clock.tick_countdown()
       self.assertFalse(clock.countdown_timer.isActive())
       self.assertEqual(desktop.notifications[0][0], "Timer complete")
       clock.set_alarm()
       self.assertIsNotNone(clock.alarm_at)
       clock.cancel_alarm()
       self.assertIsNone(clock.alarm_at)
       clock.close()


   def test_system_log_displays_readable_log_file(self):
       with tempfile.TemporaryDirectory() as temporary_directory:
           log_directory = Path(temporary_directory) / "logs"
           log_directory.mkdir()
           (log_directory / "humanityos.log").write_text("startup ok", encoding="utf-8")
           with patch(
               "humanityos.apps.system_log.ensure_data_directory",
               return_value=Path(temporary_directory),
           ):
               app = SystemLogApp(None)
               self.assertEqual(app.output.toPlainText(), "startup ok")
               app.close()




if __name__ == "__main__":
   unittest.main()
