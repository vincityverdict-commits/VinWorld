from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QKeySequence
from PySide6.QtWidgets import (
    QColorDialog,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QKeySequenceEdit,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)
from humanityos.ui.desktop import SHORTCUT_DEFAULTS


BACKUP_FORMAT = "humanityos-settings"
BACKUP_VERSION = 1


class SettingsApp(QWidget):
    def __init__(self, desktop):
        super().__init__()
        self.desktop = desktop
        root = QVBoxLayout(self)
        title = QLabel("System Settings")
        title.setStyleSheet("font-size: 19pt; font-weight: 650;")
        root.addWidget(title)
        tabs = QTabWidget()
        root.addWidget(tabs, 1)
        appearance = QWidget()
        form = QFormLayout(appearance)
        self.theme = QComboBox()
        self.theme.addItems(["Dark", "Light"])
        self.theme.setCurrentText(self.desktop.preferences.get("theme", "dark").title())
        self.theme.currentTextChanged.connect(self.save_theme)
        form.addRow("Appearance", self.theme)
        self.wallpaper = QComboBox()
        self.wallpaper.addItems(["soft", "midnight", "aurora", "custom"])
        self.wallpaper.setCurrentText(self.desktop.preferences.get("wallpaper", "soft"))
        self.wallpaper.currentTextChanged.connect(self.select_wallpaper)
        form.addRow("Desktop wallpaper", self.wallpaper)
        accent_row = QHBoxLayout()
        self.accent_label = QLabel(self.desktop.preferences.get("accent", "#91a9c5"))
        accent = QPushButton("Choose accent")
        accent.clicked.connect(self.choose_accent)
        accent_row.addWidget(self.accent_label, 1)
        accent_row.addWidget(accent)
        form.addRow("Accent color", accent_row)
        tabs.addTab(appearance, "Appearance")

        system = QWidget()
        system_layout = QVBoxLayout(system)
        note = QLabel(
            "HUMANITYOS runs with your normal Windows account permissions. "
            "Host settings open in Windows; HUMANITYOS never elevates privileges."
        )
        note.setWordWrap(True)
        note.setStyleSheet("color: #8fa9bd;")
        system_layout.addWidget(note)
        weather_note = QLabel(
            "Optional weather uses Open-Meteo. If enabled, the city name is sent to that service; "
            "no precise location is requested."
        )
        weather_note.setWordWrap(True)
        weather_note.setStyleSheet("color: #8fa9bd;")
        system_layout.addWidget(weather_note)
        weather_row = QHBoxLayout()
        self.weather_city = QLineEdit(self.desktop.preferences.get("weather_city", ""))
        self.weather_city.setPlaceholderText("City name (optional)")
        save_weather = QPushButton("Save city")
        save_weather.clicked.connect(self.save_weather_city)
        weather_row.addWidget(self.weather_city, 1)
        weather_row.addWidget(save_weather)
        system_layout.addLayout(weather_row)
        for label, uri in (
            ("Display settings", "ms-settings:display"),
            ("Sound settings", "ms-settings:sound"),
            ("Network settings", "ms-settings:network"),
            ("Privacy settings", "ms-settings:privacy"),
            ("Startup apps", "ms-settings:startupapps"),
        ):
            button = QPushButton(label)
            button.clicked.connect(lambda _checked=False, target=uri: self.open_windows_settings(target))
            system_layout.addWidget(button)
        system_layout.addStretch(1)
        tabs.addTab(system, "System")

        taskbar = QWidget()
        taskbar_layout = QVBoxLayout(taskbar)
        taskbar_layout.addWidget(QLabel("Choose up to eight pinned applications."))
        self.pinned_apps = QListWidget()
        self.pinned_apps.setMaximumHeight(220)
        selected_apps = set(self.desktop._taskbar_app_ids())
        for app_id, app_name, _description, _icon in self.desktop.app_catalog:
            if not self.desktop.is_app_enabled(app_id):
                continue
            item = QListWidgetItem(app_name)
            item.setData(Qt.ItemDataRole.UserRole, app_id)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(
                Qt.CheckState.Checked if app_id in selected_apps else Qt.CheckState.Unchecked
            )
            self.pinned_apps.addItem(item)
        taskbar_layout.addWidget(self.pinned_apps)
        taskbar_layout.addWidget(QLabel("Keyboard shortcuts"))
        shortcut_form = QFormLayout()
        self.shortcut_edits = {}
        shortcut_labels = {
            "start": "Open Start",
            "terminal": "Open Terminal",
            "next_window": "Next window",
            "new_desktop": "New desktop",
            "next_desktop": "Next desktop",
            "previous_desktop": "Previous desktop",
        }
        for name, description in shortcut_labels.items():
            saved = self.desktop.preferences.get(f"shortcut.{name}", SHORTCUT_DEFAULTS[name])
            editor = QKeySequenceEdit(QKeySequence(saved))
            self.shortcut_edits[name] = editor
            shortcut_form.addRow(description, editor)
        taskbar_layout.addLayout(shortcut_form)
        save_taskbar = QPushButton("Save taskbar and shortcuts")
        save_taskbar.clicked.connect(self.save_taskbar_configuration)
        taskbar_layout.addWidget(save_taskbar)
        taskbar_layout.addStretch(1)
        tabs.addTab(taskbar, "Taskbar & Shortcuts")

        users = QWidget()
        users_layout = QVBoxLayout(users)
        users_layout.addWidget(
            QLabel(
                "HUMANITYOS profiles are local app sessions protected by password hashes. "
                "They do not create or alter Windows accounts."
            )
        )
        create_profile = QPushButton("Create another profile")
        create_profile.clicked.connect(self.create_profile)
        users_layout.addWidget(create_profile)
        users_layout.addStretch(1)
        tabs.addTab(users, "Profiles")

        backup = QWidget()
        backup_layout = QVBoxLayout(backup)
        backup_layout.addWidget(
            QLabel(
                "Export or restore HUMANITYOS preferences only. Backups exclude password hashes, "
                "browser history, notes, files, and other private content. A manually configured "
                "weather city is included."
            )
        )
        export_button = QPushButton("Export settings")
        import_button = QPushButton("Import settings")
        export_button.clicked.connect(self.export_settings)
        import_button.clicked.connect(self.import_settings)
        backup_layout.addWidget(export_button)
        backup_layout.addWidget(import_button)
        backup_layout.addStretch(1)
        tabs.addTab(backup, "Backup")

    def save_weather_city(self) -> None:
        try:
            self.desktop.update_preferences(weather_city=self.weather_city.text())
        except ValueError as error:
            QMessageBox.warning(self, "Weather settings", str(error))
            return
        QMessageBox.information(self, "Weather settings", "Weather city preference saved.")

    def _backup_preferences(self) -> dict[str, str]:
        preferences = self.desktop.preferences
        backup = {
            "theme": preferences.get("theme", "dark"),
            "accent": preferences.get("accent", "#91a9c5"),
            "wallpaper": preferences.get("wallpaper", "soft"),
            "taskbar_apps": preferences.get(
                "taskbar_apps", "explorer,browser,terminal,notes,calculator"
            ),
            "weather_city": preferences.get("weather_city", ""),
        }
        if "wallpaper_path" in preferences:
            backup["wallpaper_path"] = preferences["wallpaper_path"]
        for name, default in SHORTCUT_DEFAULTS.items():
            backup[f"shortcut.{name}"] = preferences.get(f"shortcut.{name}", default)
        for app_id, *_ in self.desktop.app_catalog:
            backup[f"app.{app_id}.enabled"] = preferences.get(
                f"app.{app_id}.enabled", "true"
            )
        return backup

    def export_settings(self) -> None:
        filename, _ = QFileDialog.getSaveFileName(
            self, "Export HUMANITYOS settings", "humanityos-settings.json", "JSON files (*.json)"
        )
        if not filename:
            return
        payload = {
            "format": BACKUP_FORMAT,
            "version": BACKUP_VERSION,
            "preferences": self._backup_preferences(),
        }
        try:
            Path(filename).write_text(
                json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )
        except OSError as error:
            QMessageBox.critical(self, "Settings backup failed", str(error))
            return
        QMessageBox.information(self, "Settings backup", "Settings were exported successfully.")

    def import_settings(self) -> None:
        filename, _ = QFileDialog.getOpenFileName(
            self, "Import HUMANITYOS settings", str(Path.home()), "JSON files (*.json)"
        )
        if not filename:
            return
        try:
            path = Path(filename)
            if path.stat().st_size > 256_000:
                raise ValueError("The settings backup is too large.")
            payload = json.loads(path.read_text(encoding="utf-8"))
            changes = self._validate_backup(payload)
            if changes.get("wallpaper") == "custom":
                wallpaper_path = changes.get(
                    "wallpaper_path", self.desktop.preferences.get("wallpaper_path", "")
                )
                if not wallpaper_path or not Path(wallpaper_path).is_file():
                    raise ValueError("The custom wallpaper in this backup is not available.")
            self.desktop.update_preferences(**changes)
        except (OSError, UnicodeError, json.JSONDecodeError, ValueError, TypeError) as error:
            QMessageBox.warning(self, "Settings backup could not be imported", str(error))
            return
        self.theme.blockSignals(True)
        self.wallpaper.blockSignals(True)
        self.theme.setCurrentText(self.desktop.preferences["theme"].title())
        self.wallpaper.setCurrentText(self.desktop.preferences["wallpaper"])
        self.theme.blockSignals(False)
        self.wallpaper.blockSignals(False)
        self.accent_label.setText(self.desktop.preferences["accent"])
        self.weather_city.setText(self.desktop.preferences.get("weather_city", ""))
        QMessageBox.information(self, "Settings backup", "Settings were imported successfully.")

    def _validate_backup(self, payload) -> dict[str, str]:
        if (
            not isinstance(payload, dict)
            or payload.get("format") != BACKUP_FORMAT
            or type(payload.get("version")) is not int
            or payload.get("version") != BACKUP_VERSION
            or not isinstance(payload.get("preferences"), dict)
        ):
            raise ValueError("This is not a supported HUMANITYOS settings backup.")
        values = payload["preferences"]
        supported = {
            "theme",
            "accent",
            "wallpaper",
            "wallpaper_path",
            "taskbar_apps",
            "weather_city",
            *(f"shortcut.{name}" for name in SHORTCUT_DEFAULTS),
        }
        app_keys = {f"app.{item[0]}.enabled" for item in self.desktop.app_catalog}
        if any(
            not isinstance(key, str)
            or key not in supported and key not in app_keys
            or not isinstance(value, str)
            for key, value in values.items()
        ):
            raise ValueError("The backup contains unsupported or invalid preferences.")
        changes = dict(values)
        if "theme" in changes and changes["theme"] not in {"dark", "light"}:
            raise ValueError("The backup has an unsupported appearance theme.")
        if "wallpaper" in changes and changes["wallpaper"] not in {
            "soft", "midnight", "aurora", "custom"
        }:
            raise ValueError("The backup has an unsupported wallpaper.")
        if "accent" in changes and not QColor(changes["accent"]).isValid():
            raise ValueError("The backup has an invalid accent color.")
        if "weather_city" in changes and len(changes["weather_city"].strip()) > 100:
            raise ValueError("The backup has an invalid weather city.")
        if "taskbar_apps" in changes:
            app_ids = [item for item in changes["taskbar_apps"].split(",") if item]
            known_apps = {item[0] for item in self.desktop.app_catalog}
            if (
                not 1 <= len(app_ids) <= 8
                or len(app_ids) != len(set(app_ids))
                or any(app_id not in known_apps for app_id in app_ids)
            ):
                raise ValueError("The backup has an invalid taskbar configuration.")
        shortcuts = [
            changes.get(f"shortcut.{name}", self.desktop.preferences.get(
                f"shortcut.{name}", SHORTCUT_DEFAULTS[name]
            ))
            for name in SHORTCUT_DEFAULTS
        ]
        if any(not value.strip() for value in shortcuts) or len(
            [value.casefold() for value in shortcuts]
        ) != len(set(value.casefold() for value in shortcuts)):
            raise ValueError("The backup contains empty or conflicting shortcuts.")
        return changes

    def save_theme(self, theme: str) -> None:
        self.desktop.update_preferences(theme=theme.casefold())

    def select_wallpaper(self, wallpaper: str) -> None:
        if wallpaper == "custom":
            filename, _ = QFileDialog.getOpenFileName(
                self, "Choose wallpaper", str(Path.home()), "Images (*.png *.jpg *.jpeg *.bmp)"
            )
            if not filename:
                self.wallpaper.blockSignals(True)
                self.wallpaper.setCurrentText(self.desktop.preferences.get("wallpaper", "soft"))
                self.wallpaper.blockSignals(False)
                return
            self.desktop.update_preferences(wallpaper="custom", wallpaper_path=filename)
        else:
            self.desktop.update_preferences(wallpaper=wallpaper)

    def choose_accent(self) -> None:
        initial = QColor(self.desktop.preferences.get("accent", "#91a9c5"))
        color = QColorDialog.getColor(initial, self, "Choose accent color")
        if color.isValid():
            self.accent_label.setText(color.name())
            self.desktop.update_preferences(accent=color.name())

    def open_windows_settings(self, uri: str) -> None:
        if not QDesktopServices.openUrl(QUrl(uri)):
            QMessageBox.warning(self, "Windows Settings", "Windows could not open that settings page.")

    def save_taskbar_configuration(self) -> None:
        selected = [
            str(self.pinned_apps.item(index).data(Qt.ItemDataRole.UserRole))
            for index in range(self.pinned_apps.count())
            if self.pinned_apps.item(index).checkState() == Qt.CheckState.Checked
        ]
        if not selected or len(selected) > 8:
            QMessageBox.warning(
                self, "Taskbar", "Select between one and eight applications to pin."
            )
            return
        shortcuts = {
            f"shortcut.{name}": editor.keySequence().toString()
            for name, editor in self.shortcut_edits.items()
        }
        normalized = [value.casefold() for value in shortcuts.values()]
        if any(not value for value in normalized) or len(normalized) != len(set(normalized)):
            QMessageBox.warning(
                self, "Keyboard shortcuts", "Shortcuts must be set and must not conflict."
            )
            return
        try:
            self.desktop.update_preferences(taskbar_apps=",".join(selected), **shortcuts)
        except ValueError as error:
            QMessageBox.warning(self, "Taskbar & Shortcuts", str(error))

    def create_profile(self) -> None:
        username, accepted = QInputDialog.getText(self, "New profile", "Profile name:")
        if not accepted:
            return
        password, accepted = QInputDialog.getText(
            self, "New profile", "Password (at least 8 characters):", QLineEdit.EchoMode.Password
        )
        if not accepted:
            return
        confirmation, accepted = QInputDialog.getText(
            self, "New profile", "Confirm password:", QLineEdit.EchoMode.Password
        )
        if not accepted:
            return
        if password != confirmation:
            QMessageBox.warning(self, "New profile", "The passwords do not match.")
            return
        try:
            profile = self.desktop.database.create_profile(username, password)
        except ValueError as error:
            QMessageBox.warning(self, "New profile", str(error))
            return
        QMessageBox.information(
            self,
            "Profile created",
            f"{profile.username} can sign in from the HUMANITYOS lock screen.",
        )
