from __future__ import annotations


import os
import tempfile
import unittest
from pathlib import Path


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


from PySide6.QtWidgets import QApplication, QDialog


from humanityos.core.database import Database
from humanityos.ui.login import LoginDialog




class LoginDialogTests(unittest.TestCase):
   @classmethod
   def setUpClass(cls):
       cls.application = QApplication.instance() or QApplication([])


   def setUp(self):
       self.temporary_directory = tempfile.TemporaryDirectory()
       self.addCleanup(self.temporary_directory.cleanup)
       self.database = Database(Path(self.temporary_directory.name) / "humanity.db")


   def test_first_run_creates_a_protected_profile(self):
       dialog = LoginDialog(self.database)
       dialog.username.setText("Ada")
       dialog.password.setText("correct horse battery")
       dialog._submit()
       self.assertEqual(dialog.profile.username, "Ada")
       self.assertEqual(dialog.result(), QDialog.DialogCode.Accepted)
       dialog.deleteLater()


   def test_sign_in_reports_invalid_password_then_accepts_valid_one(self):
       profile = self.database.create_profile("Lin", "another correct password")
       dialog = LoginDialog(self.database)
       dialog.password.setText("wrong password")
       dialog._submit()
       self.assertIsNone(dialog.profile)
       self.assertIn("not correct", dialog.error.text())
       dialog.password.setText("another correct password")
       dialog._submit()
       self.assertEqual(dialog.profile, profile)
       self.assertEqual(dialog.result(), QDialog.DialogCode.Accepted)
       dialog.deleteLater()




if __name__ == "__main__":
   unittest.main()
