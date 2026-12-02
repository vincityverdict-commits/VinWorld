from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)


class StickyNotesApp(QWidget):
    def __init__(self, desktop):
        super().__init__()
        self.database = desktop.database
        self.profile_id = desktop.profile.profile_id
        self.note_id: int | None = None
        layout = QVBoxLayout(self)
        heading = QLabel("Sticky Notes")
        heading.setStyleSheet("font-size:19pt;font-weight:650;")
        layout.addWidget(heading)
        splitter = QSplitter()
        left = QWidget()
        left_layout = QVBoxLayout(left)
        actions = QHBoxLayout()
        new_note = QPushButton("New note")
        delete = QPushButton("Delete")
        new_note.setObjectName("accentButton")
        new_note.clicked.connect(self.create_note)
        delete.clicked.connect(self.delete_note)
        actions.addWidget(new_note)
        actions.addWidget(delete)
        left_layout.addLayout(actions)
        self.notes = QListWidget()
        self.notes.currentRowChanged.connect(self.select_note)
        left_layout.addWidget(self.notes, 1)
        right = QWidget()
        right_layout = QVBoxLayout(right)
        self.title = QLineEdit()
        self.title.setPlaceholderText("Note title")
        self.body = QTextEdit()
        self.body.setPlaceholderText("Write a quick note…")
        self.title.textEdited.connect(self.schedule_save)
        self.body.textChanged.connect(self.schedule_save)
        right_layout.addWidget(self.title)
        right_layout.addWidget(self.body, 1)
        self.status = QLabel("Notes save automatically.")
        right_layout.addWidget(self.status)
        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setStretchFactor(1, 1)
        layout.addWidget(splitter, 1)
        self.save_timer = QTimer(self)
        self.save_timer.setSingleShot(True)
        self.save_timer.setInterval(450)
        self.save_timer.timeout.connect(self.save_current)
        self._loading = False
        self.refresh()

    def refresh(self) -> None:
        self.save_current()
        self._loading = True
        self.notes.clear()
        for note in self.database.sticky_notes(self.profile_id):
            self.notes.addItem(f"{note['title'] or 'Untitled note'}")
            self.notes.item(self.notes.count() - 1).setData(256, int(note["id"]))
        self._loading = False
        if self.notes.count():
            self.notes.setCurrentRow(0)
        else:
            self.note_id = None
            self.title.clear()
            self.body.clear()

    def create_note(self) -> None:
        self.save_current()
        note_id = self.database.create_sticky_note(self.profile_id)
        self.refresh()
        for row in range(self.notes.count()):
            if self.notes.item(row).data(256) == note_id:
                self.notes.setCurrentRow(row)
                break
        self.title.setFocus()

    def select_note(self, row: int) -> None:
        if self._loading:
            return
        self.save_timer.stop()
        self.save_current()
        item = self.notes.item(row) if row >= 0 else None
        self.note_id = int(item.data(256)) if item is not None else None
        selected = next(
            (note for note in self.database.sticky_notes(self.profile_id) if note["id"] == self.note_id),
            None,
        )
        self._loading = True
        self.title.setText(str(selected["title"]) if selected else "")
        self.body.setPlainText(str(selected["body"]) if selected else "")
        self._loading = False

    def schedule_save(self) -> None:
        if self._loading or self.note_id is None:
            return
        self.status.setText("Saving…")
        self.save_timer.start()

    def save_current(self) -> None:
        self.save_timer.stop()
        if self.note_id is None:
            return
        self.database.update_sticky_note(
            self.profile_id,
            self.note_id,
            self.title.text(),
            self.body.toPlainText(),
        )
        for index in range(self.notes.count()):
            item = self.notes.item(index)
            if item.data(256) == self.note_id:
                item.setText(self.title.text().strip() or "Untitled note")
                break
        self.status.setText("Saved")

    def delete_note(self) -> None:
        if self.note_id is None:
            return
        answer = QMessageBox.question(
            self,
            "Delete note",
            "Delete this sticky note permanently?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.save_timer.stop()
        self.database.remove_sticky_note(self.profile_id, self.note_id)
        self.note_id = None
        self.refresh()

    def closeEvent(self, event) -> None:
        self.save_current()
        event.accept()
