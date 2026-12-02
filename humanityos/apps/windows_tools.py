from __future__ import annotations

from PySide6.QtCore import QProcess, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QLabel, QMessageBox, QPushButton, QVBoxLayout, QWidget


class WindowsToolApp(QWidget):
    TOOLS = {
        "device_manager": (
            "Device Manager",
            "Windows Device Manager provides hardware and driver controls.",
            "mmc.exe",
            ["devmgmt.msc"],
        ),
        "security_center": (
            "Windows Security",
            "Open Windows Security to review protection and privacy status.",
            "ms-settings:windowsdefender",
            [],
        ),
        "control_panel": (
            "Control Panel",
            "Open the classic Windows Control Panel.",
            "control.exe",
            [],
        ),
    }

    def __init__(self, desktop, tool_id: str):
        super().__init__()
        self.tool_id = tool_id
        title, description, _target, _arguments = self.TOOLS[tool_id]
        layout = QVBoxLayout(self)
        heading = QLabel(title)
        heading.setStyleSheet("font-size:19pt;font-weight:650;")
        layout.addWidget(heading)
        text = QLabel(
            description
            + "\n\nThis opens a Windows component using the current account's normal permissions."
        )
        text.setWordWrap(True)
        text.setStyleSheet(f"color:{desktop.palette['muted']};")
        layout.addWidget(text)
        button = QPushButton(f"Open {title}")
        button.clicked.connect(self.open_tool)
        layout.addWidget(button)
        layout.addStretch(1)

    def open_tool(self) -> None:
        _title, _description, target, arguments = self.TOOLS[self.tool_id]
        if target.startswith("ms-settings:"):
            opened = QDesktopServices.openUrl(QUrl(target))
        else:
            opened, _pid = QProcess.startDetached(target, arguments)
        if not opened:
            QMessageBox.warning(
                self,
                "Could not open Windows component",
                f"Windows could not open {target}.",
            )


def device_manager(desktop):
    return WindowsToolApp(desktop, "device_manager")


def security_center(desktop):
    return WindowsToolApp(desktop, "security_center")


def control_panel(desktop):
    return WindowsToolApp(desktop, "control_panel")
