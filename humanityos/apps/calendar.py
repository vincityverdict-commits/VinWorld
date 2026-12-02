from __future__ import annotations

from PySide6.QtCore import QDate
from PySide6.QtWidgets import (
    QCalendarWidget,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class CalendarApp(QWidget):
    def __init__(self, desktop):
        super().__init__()
        self.desktop = desktop
        layout = QHBoxLayout(self)
        self.calendar = QCalendarWidget()
        layout.addWidget(self.calendar, 2)
        right = QVBoxLayout()
        self.events = QListWidget()
        right.addWidget(self.events, 1)
        self.title = QLineEdit()
        self.title.setPlaceholderText("Event name")
        form = QFormLayout()
        form.addRow("New event", self.title)
        right.addLayout(form)
        actions = QHBoxLayout()
        add = QPushButton("Add event")
        remove = QPushButton("Remove selected")
        add.setObjectName("accentButton")
        add.clicked.connect(self.add_event)
        remove.clicked.connect(self.remove_event)
        actions.addWidget(add)
        actions.addWidget(remove)
        right.addLayout(actions)
        layout.addLayout(right, 1)
        self.calendar.selectionChanged.connect(self.refresh)
        self.refresh()

    def refresh(self) -> None:
        selected = self.calendar.selectedDate().toString("yyyy-MM-dd")
        with self.desktop.database.connect() as connection:
            events = connection.execute(
                "SELECT id, title FROM calendar_events WHERE profile_id = ? AND event_date = ? ORDER BY title",
                (self.desktop.profile.profile_id, selected),
            ).fetchall()
        self.events.clear()
        for event in events:
            self.events.addItem(f"{event['id']}|{event['title']}")

    def add_event(self) -> None:
        title = self.title.text().strip()
        if not title:
            QMessageBox.information(self, "Calendar", "Enter an event name.")
            return
        selected = self.calendar.selectedDate().toString("yyyy-MM-dd")
        with self.desktop.database.connect() as connection:
            connection.execute(
                "INSERT INTO calendar_events(profile_id, title, event_date) VALUES (?, ?, ?)",
                (self.desktop.profile.profile_id, title, selected),
            )
        self.title.clear()
        self.desktop.notify("Calendar", f"Added “{title}” for {selected}.")
        self.refresh()

    def remove_event(self) -> None:
        item = self.events.currentItem()
        if item is None:
            return
        event_id = int(item.text().split("|", 1)[0])
        answer = QMessageBox.question(self, "Remove event", "Remove this calendar event?")
        if answer != QMessageBox.StandardButton.Yes:
            return
        with self.desktop.database.connect() as connection:
            connection.execute(
                "DELETE FROM calendar_events WHERE id = ? AND profile_id = ?",
                (event_id, self.desktop.profile.profile_id),
            )
        self.refresh()
