from __future__ import annotations


from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
   QComboBox,
   QDialog,
   QFormLayout,
   QLabel,
   QLineEdit,
   QMessageBox,
   QPushButton,
   QVBoxLayout,
   QWidget,
)


from humanityos.core.database import Database, Profile
from humanityos.ui.theme import palette_for, register_system_fonts, stylesheet




class LoginDialog(QDialog):
   def __init__(self, database: Database, parent: QWidget | None = None):
       super().__init__(parent)
       register_system_fonts()
       self.database = database
       self.profile: Profile | None = None
       self.setWindowTitle("HUMANITYOS · Sign in")
       self.setFixedSize(440, 450)
       self.setStyleSheet(stylesheet("dark"))
       palette = palette_for("dark")


       layout = QVBoxLayout(self)
       layout.setContentsMargins(34, 30, 34, 28)
       layout.setSpacing(14)
       logo = QLabel("HUMANITY")
       logo.setStyleSheet(
           f"font-size:15pt;font-weight:650;color:{palette['accent']};letter-spacing:1px;"
       )
       layout.addWidget(logo)
       title = QLabel("Welcome back" if database.profile_count() else "Create your profile")
       title.setStyleSheet("font-size: 25pt; font-weight: 600;")
       layout.addWidget(title)
       detail = QLabel(
           "Your HUMANITYOS session is protected by a local profile password.\n"
           "This does not replace Windows sign-in or encrypt files."
       )
       detail.setWordWrap(True)
       detail.setStyleSheet(f"color:{palette['muted']};")
       layout.addWidget(detail)


       form = QFormLayout()
       form.setVerticalSpacing(12)
       self.username = QLineEdit()
       self.username.setPlaceholderText("Profile name")
       self.profiles = QComboBox()
       self.profiles.addItems([profile.username for profile in database.list_profiles()])
       self.password = QLineEdit()
       self.password.setPlaceholderText("Password (8+ characters)")
       self.password.setEchoMode(QLineEdit.EchoMode.Password)


       self.first_run = database.profile_count() == 0
       if self.first_run:
           form.addRow("Profile", self.username)
       else:
           form.addRow("Profile", self.profiles)
       form.addRow("Password", self.password)
       layout.addLayout(form)
       layout.addStretch(1)


       self.error = QLabel("")
       self.error.setStyleSheet(f"color:{palette['danger']};")
       layout.addWidget(self.error)
       self.submit = QPushButton("Create profile" if self.first_run else "Sign in")
       self.submit.setObjectName("accentButton")
       self.submit.clicked.connect(self._submit)
       self.password.returnPressed.connect(self._submit)
       layout.addWidget(self.submit)


   def _submit(self) -> None:
       username = self.username.text().strip() if self.first_run else self.profiles.currentText()
       password = self.password.text()
       try:
           if self.first_run:
               self.profile = self.database.create_profile(username, password)
           else:
               self.profile = self.database.authenticate(username, password)
               if self.profile is None:
                   self.error.setText("That profile name or password is not correct.")
                   self.password.clear()
                   self.password.setFocus()
                   return
       except ValueError as error:
           self.error.setText(str(error))
           return
       self.accept()

