from __future__ import annotations

from pathlib import Path

import psutil
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)


class ControlPanelApp(QWidget):
    def __init__(self, desktop):
        super().__init__()
        self.desktop = desktop
        root = QHBoxLayout(self)
        self.navigation = QListWidget()
        self.navigation.addItems(
            ["Personalization", "Applications", "System & devices", "Storage"]
        )
        self.navigation.setFixedWidth(190)
        self.pages = QStackedWidget()
        root.addWidget(self.navigation)
        root.addWidget(self.pages, 1)
        self.navigation.currentRowChanged.connect(self.pages.setCurrentIndex)
        self.pages.addWidget(self._personalization_page())
        self.pages.addWidget(self._applications_page())
        self.pages.addWidget(self._system_page())
        self.pages.addWidget(self._storage_page())
        self.navigation.setCurrentRow(0)

    def _page(self, title: str) -> tuple[QWidget, QVBoxLayout]:
        page = QWidget()
        layout = QVBoxLayout(page)
        heading = QLabel(title)
        heading.setStyleSheet("font-size:19pt;font-weight:650;")
        layout.addWidget(heading)
        return page, layout

    def _personalization_page(self) -> QWidget:
        page, layout = self._page("Personalization")
        form = QFormLayout()
        self.theme = QComboBox()
        self.theme.addItems(["Dark", "Light"])
        self.theme.setCurrentText(self.desktop.preferences.get("theme", "dark").title())
        self.theme.currentTextChanged.connect(
            lambda value: self._set_preference(theme=value.casefold())
        )
        form.addRow("Appearance", self.theme)
        self.wallpaper = QComboBox()
        self.wallpaper.addItems(["soft", "midnight", "aurora", "custom"])
        self.wallpaper.setCurrentText(self.desktop.preferences.get("wallpaper", "soft"))
        self.wallpaper.currentTextChanged.connect(self._set_wallpaper)
        form.addRow("Wallpaper", self.wallpaper)
        layout.addLayout(form)
        accent_row = QHBoxLayout()
        self.accent_label = QLabel(self.desktop.preferences.get("accent", "#91a9c5"))
        choose_accent = QPushButton("Choose accent")
        choose_accent.clicked.connect(self._choose_accent)
        accent_row.addWidget(self.accent_label, 1)
        accent_row.addWidget(choose_accent)
        layout.addLayout(accent_row)
        layout.addWidget(QLabel("These options change only the HUMANITYOS profile."))
        layout.addStretch(1)
        return page

    def _applications_page(self) -> QWidget:
        page, layout = self._page("Applications")
        layout.addWidget(QLabel("Enable or hide built-in apps for this HUMANITYOS profile."))
        body = QWidget()
        apps_layout = QVBoxLayout(body)
        for app_id, title, _description, _icon in self.desktop.app_catalog:
            if app_id in {"settings", "app_store", "control_panel"}:
                continue
            checkbox = QCheckBox(title)
            checkbox.setChecked(self.desktop.is_app_enabled(app_id))
            checkbox.toggled.connect(
                lambda enabled, target=app_id: self._set_app_enabled(target, enabled)
            )
            apps_layout.addWidget(checkbox)
        apps_layout.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(body)
        layout.addWidget(scroll, 1)
        return page

    def _system_page(self) -> QWidget:
        page, layout = self._page("System & devices")
        text = QLabel(
            "HUMANITYOS runs on Windows and uses your signed-in account. "
            "Host hardware, network, display, and sound are managed by Windows."
        )
        text.setWordWrap(True)
        layout.addWidget(text)
        for title, uri in (
            ("Windows Display settings", "ms-settings:display"),
            ("Windows Sound settings", "ms-settings:sound"),
            ("Windows Network settings", "ms-settings:network"),
            ("Windows Privacy settings", "ms-settings:privacy"),
            ("Windows Startup apps", "ms-settings:startupapps"),
        ):
            button = QPushButton(title)
            button.clicked.connect(lambda _checked=False, target=uri: self._open_windows(target))
            layout.addWidget(button)
        layout.addStretch(1)
        return page

    def _storage_page(self) -> QWidget:
        page, layout = self._page("Storage")
        try:
            drives = []
            for partition in psutil.disk_partitions(all=False):
                try:
                    usage = psutil.disk_usage(partition.mountpoint)
                except (OSError, PermissionError):
                    continue
                drives.append(
                    f"{partition.device} · {usage.free / 1024**3:.1f} GB free "
                    f"of {usage.total / 1024**3:.1f} GB"
                )
            label = QLabel("\n".join(drives) if drives else "No mounted drives were found.")
        except psutil.Error as error:
            label = QLabel(f"Storage information is unavailable: {error}")
        label.setWordWrap(True)
        layout.addWidget(label)
        library = QPushButton("Open HUMANITYOS Library")
        library.clicked.connect(lambda: self.desktop.open_app("library"))
        layout.addWidget(library)
        layout.addStretch(1)
        return page

    def _set_preference(self, **changes: str) -> None:
        try:
            self.desktop.update_preferences(**changes)
        except ValueError as error:
            QMessageBox.warning(self, "Control Panel", str(error))

    def _set_wallpaper(self, value: str) -> None:
        if value == "custom":
            filename, _ = QFileDialog.getOpenFileName(
                self, "Choose wallpaper", str(Path.home()), "Images (*.png *.jpg *.jpeg *.bmp)"
            )
            if not filename:
                self.wallpaper.blockSignals(True)
                self.wallpaper.setCurrentText(self.desktop.preferences.get("wallpaper", "soft"))
                self.wallpaper.blockSignals(False)
                return
            self._set_preference(wallpaper="custom", wallpaper_path=filename)
        else:
            self._set_preference(wallpaper=value)

    def _choose_accent(self) -> None:
        color = QColorDialog.getColor(
            QColor(self.desktop.preferences.get("accent", "#91a9c5")), self
        )
        if color.isValid():
            self._set_preference(accent=color.name())
            self.accent_label.setText(color.name())

    def _set_app_enabled(self, app_id: str, enabled: bool) -> None:
        self.desktop.set_app_enabled(app_id, enabled)

    @staticmethod
    def _open_windows(uri: str) -> None:
        if not QDesktopServices.openUrl(QUrl(uri)):
            QMessageBox.warning(None, "Windows Settings", "Windows could not open that settings page.")
