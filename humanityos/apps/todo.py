from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)


class TodoApp(QWidget):
    def __init__(self, desktop):
        super().__init__()
        self.desktop = desktop
        self.database = desktop.database
        self.profile_id = desktop.profile.profile_id
        layout = QVBoxLayout(self)
        self.entry = QLineEdit()
        self.entry.setPlaceholderText("Add a task")
        self.entry.returnPressed.connect(self.add_task)
        add = QPushButton("Add task")
        add.setObjectName("accentButton")
        add.clicked.connect(self.add_task)
        entry_row = QHBoxLayout()
        entry_row.addWidget(self.entry, 1)
        entry_row.addWidget(add)
        layout.addLayout(entry_row)
        self.tasks_layout = QVBoxLayout()
        self.tasks_layout.setSpacing(6)
        host = QWidget()
        host.setLayout(self.tasks_layout)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(host)
        layout.addWidget(scroll, 1)
        self.refresh()

    def add_task(self) -> None:
        try:
            self.database.add_todo(self.profile_id, self.entry.text())
        except ValueError as error:
            QMessageBox.information(self, "To-do", str(error))
            return
        self.entry.clear()
        self.refresh()

    def refresh(self) -> None:
        while self.tasks_layout.count():
            item = self.tasks_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        items = self.database.todo_items(self.profile_id)
        if not items:
            self.tasks_layout.addWidget(self._label("Your task list is empty. Add a task above."))
        for item in items:
            task_id = int(item["id"])
            checkbox = QCheckBox(str(item["task"]))
            checkbox.setChecked(bool(item["completed"]))
            if item["completed"]:
                checkbox.setStyleSheet("text-decoration:line-through;color:#8fa9bd;")
            checkbox.stateChanged.connect(
                lambda state, target=task_id: self.set_completed(
                    target, state == Qt.CheckState.Checked.value
                )
            )
            remove = QPushButton("Remove")
            remove.clicked.connect(lambda _checked=False, target=task_id: self.remove_task(target))
            row = QHBoxLayout()
            row.addWidget(checkbox, 1)
            row.addWidget(remove)
            self.tasks_layout.addLayout(row)
        self.tasks_layout.addStretch(1)

    @staticmethod
    def _label(text: str):
        return QLabel(text)

    def set_completed(self, task_id: int, completed: bool) -> None:
        self.database.set_todo_completed(self.profile_id, task_id, completed)
        self.refresh()

    def remove_task(self, task_id: int) -> None:
        self.database.remove_todo(self.profile_id, task_id)
        self.refresh()
