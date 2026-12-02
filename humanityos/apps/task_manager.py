from __future__ import annotations

import os

import psutil
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)


class TaskManagerApp(QWidget):
    def __init__(self, _desktop):
        super().__init__()
        layout = QVBoxLayout(self)
        self.summary = QLabel()
        layout.addWidget(self.summary)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["PID", "Process", "CPU", "Memory"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table, 1)
        actions = QHBoxLayout()
        refresh = QPushButton("Refresh")
        end = QPushButton("End task")
        end.setStyleSheet("color: #ff7187;")
        refresh.clicked.connect(self.refresh)
        end.clicked.connect(self.end_task)
        actions.addWidget(refresh)
        actions.addWidget(end)
        actions.addStretch(1)
        layout.addLayout(actions)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(2500)
        self.refresh()

    def refresh(self) -> None:
        try:
            cpu = psutil.cpu_percent(interval=None)
            memory = psutil.virtual_memory()
            disk = psutil.disk_usage(os.environ.get("SystemDrive", "C:\\") + "\\")
            network = psutil.net_io_counters()
            network_text = (
                f"↓ {network.bytes_recv / 1024**2:.0f} MB / "
                f"↑ {network.bytes_sent / 1024**2:.0f} MB"
                if network is not None
                else "unavailable"
            )
            self.summary.setText(
                f"CPU  {cpu:.0f}%     Memory  {memory.percent:.0f}% "
                f"({memory.used / 1024**3:.1f} / {memory.total / 1024**3:.1f} GB)     "
                f"System disk  {disk.percent:.0f}% used     "
                f"Network  {network_text}"
            )
            rows = []
            for process in psutil.process_iter(["pid", "name", "memory_info"]):
                try:
                    info = process.info
                    if info["pid"] == 0:
                        continue
                    rows.append(
                        (
                            info["pid"],
                            info["name"] or "Unknown",
                            process.cpu_percent(None),
                            info["memory_info"].rss if info["memory_info"] else 0,
                        )
                    )
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            rows.sort(key=lambda item: item[3], reverse=True)
        except (OSError, psutil.Error) as error:
            QMessageBox.warning(self, "Task Manager", str(error))
            return
        self.table.setRowCount(len(rows))
        for row_index, (pid, name, cpu_percent, memory_bytes) in enumerate(rows):
            values = (str(pid), name, f"{cpu_percent:.1f}%", f"{memory_bytes / 1024**2:.1f} MB")
            for column, value in enumerate(values):
                self.table.setItem(row_index, column, QTableWidgetItem(value))

    def end_task(self) -> None:
        row = self.table.currentRow()
        item = self.table.item(row, 0) if row >= 0 else None
        if item is None:
            QMessageBox.information(self, "Task Manager", "Select a process first.")
            return
        pid = int(item.text())
        if pid <= 4 or pid == os.getpid():
            QMessageBox.warning(self, "Task Manager", "This protected process cannot be ended here.")
            return
        name = self.table.item(row, 1).text()
        answer = QMessageBox.warning(
            self,
            "End task",
            f"Force-close {name} (PID {pid})? Unsaved work in that process may be lost.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            psutil.Process(pid).terminate()
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.Error) as error:
            QMessageBox.critical(self, "Cannot end task", str(error))
        self.refresh()
