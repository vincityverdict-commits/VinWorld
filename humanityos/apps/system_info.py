from __future__ import annotations

import platform
import os
import shutil
import socket

import psutil
from PySide6.QtWidgets import QFormLayout, QLabel, QScrollArea, QVBoxLayout, QWidget


class SystemInfoApp(QWidget):
    def __init__(self, _desktop):
        super().__init__()
        layout = QVBoxLayout(self)
        title = QLabel("System Information")
        title.setStyleSheet("font-size: 18pt; font-weight: 650;")
        layout.addWidget(title)
        content = QWidget()
        form = QFormLayout(content)
        memory = psutil.virtual_memory()
        drive = shutil.disk_usage(os.environ.get("SystemDrive", "C:") + "\\")
        values = (
            ("Operating system", f"{platform.system()} {platform.release()} ({platform.version()})"),
            ("Computer", platform.node()),
            ("Architecture", platform.machine()),
            ("Processor", platform.processor() or "Not reported"),
            ("Logical processors", str(psutil.cpu_count(logical=True) or "Unknown")),
            ("Physical processors", str(psutil.cpu_count(logical=False) or "Unknown")),
            ("Memory", f"{memory.total / 1024**3:.1f} GB total"),
            ("System drive", f"{drive.used / 1024**3:.1f} GB used of {drive.total / 1024**3:.1f} GB"),
            ("User", __import__("getpass").getuser()),
            ("Hostname", socket.gethostname()),
        )
        for label, value in values:
            form.addRow(label, QLabel(value))
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(content)
        layout.addWidget(scroll, 1)
