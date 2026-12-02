from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)

from humanityos.core.paths import ensure_data_directory


class SystemLogApp(QWidget):
    def __init__(self, _desktop):
        super().__init__()
        layout = QVBoxLayout(self)
        title = QLabel("System Logs")
        title.setStyleSheet("font-size:19pt;font-weight:650;")
        layout.addWidget(title)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setStyleSheet("font-family:Consolas,monospace;")
        layout.addWidget(self.output, 1)
        actions = QHBoxLayout()
        refresh = QPushButton("Refresh")
        open_folder = QPushButton("Open log folder")
        refresh.clicked.connect(self.refresh)
        open_folder.clicked.connect(self.open_folder)
        actions.addWidget(refresh)
        actions.addWidget(open_folder)
        actions.addStretch(1)
        layout.addLayout(actions)
        self.refresh()

    @property
    def log_path(self) -> Path:
        return ensure_data_directory() / "logs" / "humanityos.log"

    def refresh(self) -> None:
        try:
            text = self.log_path.read_text(encoding="utf-8") if self.log_path.exists() else ""
        except OSError as error:
            QMessageBox.warning(self, "System Logs", str(error))
            return
        self.output.setPlainText(text or "No HUMANITYOS log entries yet.")
        cursor = self.output.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        self.output.setTextCursor(cursor)

    def open_folder(self) -> None:
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices

        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.log_path.parent))):
            QMessageBox.warning(self, "System Logs", "Windows could not open the log folder.")
