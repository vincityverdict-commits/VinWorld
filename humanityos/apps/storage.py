from __future__ import annotations

import psutil
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)


class StorageAnalyzerApp(QWidget):
    def __init__(self, _desktop):
        super().__init__()
        layout = QVBoxLayout(self)
        title = QLabel("Storage Analysis")
        title.setStyleSheet("font-size:19pt;font-weight:650;")
        layout.addWidget(title)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(
            ["Volume", "File system", "Used", "Free", "Capacity"]
        )
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table, 1)
        refresh = QPushButton("Refresh storage")
        refresh.clicked.connect(self.refresh)
        layout.addWidget(refresh)
        self.refresh()

    def refresh(self) -> None:
        try:
            partitions = psutil.disk_partitions(all=False)
            rows = []
            for partition in partitions:
                try:
                    usage = psutil.disk_usage(partition.mountpoint)
                except (OSError, psutil.Error):
                    continue
                rows.append((partition, usage))
        except (OSError, psutil.Error) as error:
            QMessageBox.warning(self, "Storage Analysis", str(error))
            return
        self.table.setRowCount(len(rows))
        for row_index, (partition, usage) in enumerate(rows):
            values = (
                partition.mountpoint,
                partition.fstype or "Unknown",
                f"{usage.used / 1024**3:.1f} GB",
                f"{usage.free / 1024**3:.1f} GB",
                f"{usage.percent:.0f}%",
            )
            for column, value in enumerate(values):
                self.table.setItem(row_index, column, QTableWidgetItem(value))
