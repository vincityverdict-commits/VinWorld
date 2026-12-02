from __future__ import annotations

import os
import socket

import psutil
from PySide6.QtCore import QProcess, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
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


class NetworkManagerApp(QWidget):
    def __init__(self, _desktop):
        super().__init__()
        layout = QVBoxLayout(self)
        title = QLabel("Network Manager")
        title.setStyleSheet("font-size:19pt;font-weight:650;")
        layout.addWidget(title)
        self.summary = QLabel("Adapter status is read from Windows.")
        self.summary.setStyleSheet("color:#8fa9bd;")
        layout.addWidget(self.summary)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(
            ["Adapter", "Status", "IPv4 address", "Received", "Sent"]
        )
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table, 1)
        actions = QHBoxLayout()
        refresh = QPushButton("Refresh adapters")
        diagnostics = QPushButton("Run DNS diagnostics")
        windows = QPushButton("Windows network settings")
        refresh.clicked.connect(self.refresh)
        diagnostics.clicked.connect(self.run_diagnostics)
        windows.clicked.connect(self.open_network_settings)
        actions.addWidget(refresh)
        actions.addWidget(diagnostics)
        actions.addStretch(1)
        actions.addWidget(windows)
        layout.addLayout(actions)
        self.output = QLabel()
        self.output.setWordWrap(True)
        layout.addWidget(self.output)
        self.process = QProcess(self)
        self.process.readyReadStandardOutput.connect(self.read_output)
        self.process.readyReadStandardError.connect(self.read_output)
        self.process.finished.connect(self.finished)
        self.process.errorOccurred.connect(self.process_error)
        self.refresh_timer = QTimer(self)
        self.refresh_timer.timeout.connect(self.refresh)
        self.refresh_timer.start(5000)
        self.refresh()

    def refresh(self) -> None:
        try:
            stats = psutil.net_if_stats()
            addresses = psutil.net_if_addrs()
            counters = psutil.net_io_counters(pernic=True)
        except (OSError, psutil.Error) as error:
            QMessageBox.warning(self, "Network Manager", str(error))
            return
        self.table.setRowCount(len(stats))
        total_sent = 0
        total_received = 0
        for row, (name, state) in enumerate(sorted(stats.items())):
            ipv4 = ", ".join(
                item.address
                for item in addresses.get(name, [])
                if item.family == socket.AF_INET and not item.address.startswith("127.")
            )
            traffic = counters.get(name)
            received = traffic.bytes_recv if traffic else 0
            sent = traffic.bytes_sent if traffic else 0
            total_received += received
            total_sent += sent
            values = (
                name,
                "Connected" if state.isup else "Disconnected",
                ipv4 or "—",
                f"{received / 1024**2:.1f} MB",
                f"{sent / 1024**2:.1f} MB",
            )
            for column, value in enumerate(values):
                self.table.setItem(row, column, QTableWidgetItem(value))
        self.summary.setText(
            f"Total interface traffic · received {total_received / 1024**2:.1f} MB · "
            f"sent {total_sent / 1024**2:.1f} MB"
        )

    def run_diagnostics(self) -> None:
        if os.name != "nt":
            QMessageBox.information(self, "Network diagnostics", "DNS diagnostics require Windows.")
            return
        if self.process.state() != QProcess.ProcessState.NotRunning:
            QMessageBox.information(self, "Network diagnostics", "A diagnostic is already running.")
            return
        self.output.setText("Checking DNS resolution for example.com…")
        self.process.start("nslookup.exe", ["example.com"])

    def open_network_settings(self) -> None:
        if not QDesktopServices.openUrl(QUrl("ms-settings:network")):
            QMessageBox.warning(
                self, "Windows Settings", "Windows could not open network settings."
            )

    def read_output(self) -> None:
        data = bytes(self.process.readAllStandardOutput()) + bytes(self.process.readAllStandardError())
        self.output.setText(self.output.text() + data.decode("mbcs", errors="replace"))

    def finished(self, exit_code: int, _status) -> None:
        self.read_output()
        self.output.setText(f"{self.output.text()}\nDNS diagnostic exited with code {exit_code}.")

    def process_error(self, _error) -> None:
        self.output.setText(f"DNS diagnostic failed: {self.process.errorString()}")
