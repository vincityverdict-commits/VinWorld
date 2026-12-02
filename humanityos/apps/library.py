from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QPixmap
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMessageBox,
    QPushButton,
    QComboBox,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from humanityos.core.paths import ensure_library_directory


def available_destination(folder: Path, name: str) -> Path:
    target = folder / name
    if not target.exists():
        return target
    source = Path(name)
    index = 2
    while True:
        candidate = folder / f"{source.stem} ({index}){source.suffix}"
        if not candidate.exists():
            return candidate
        index += 1


def copy_into_library(source: Path, folder: Path) -> Path:
    source = source.expanduser().resolve(strict=True)
    folder = folder.resolve()
    if not source.is_file() and not source.is_dir():
        raise ValueError("Choose a regular file or folder to import.")
    if source == folder or folder in source.parents or source in folder.parents:
        raise ValueError("A library folder cannot be copied into itself.")
    destination = available_destination(folder, source.name)
    if source.is_dir():
        shutil.copytree(source, destination)
    else:
        shutil.copy2(source, destination)
    return destination


class FileDropTarget(QFrame):
    paths_dropped = Signal(list)

    def __init__(self):
        super().__init__()
        self.setAcceptDrops(True)
        self.setObjectName("libraryDropTarget")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        label = QLabel("Drop files or folders here to copy them into My Files")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setStyleSheet("color:#8fa9bd;")
        layout.addWidget(label)

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls() and any(
            url.isLocalFile() for url in event.mimeData().urls()
        ):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event) -> None:
        paths = [
            Path(url.toLocalFile())
            for url in event.mimeData().urls()
            if url.isLocalFile()
        ]
        if paths:
            self.paths_dropped.emit(paths)
            event.acceptProposedAction()
        else:
            event.ignore()


class LibraryApp(QWidget):
    def __init__(self, desktop):
        super().__init__()
        self.desktop = desktop
        self.database = desktop.database
        self.profile_id = desktop.profile.profile_id
        self.library_path = ensure_library_directory(self.profile_id)
        self.setAcceptDrops(True)
        layout = QVBoxLayout(self)
        title = QLabel("My Library")
        title.setStyleSheet("font-size:19pt;font-weight:650;")
        layout.addWidget(title)
        description = QLabel(
            "Import personal files by copying them into HUMANITYOS, or add shortcuts to games already on this PC."
        )
        description.setWordWrap(True)
        description.setStyleSheet("color:#8fa9bd;")
        layout.addWidget(description)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)

        files_page = QWidget()
        files_layout = QVBoxLayout(files_page)
        file_actions = QHBoxLayout()
        import_files = QPushButton("Import files")
        import_folder = QPushButton("Import folder")
        import_files.setObjectName("accentButton")
        import_files.clicked.connect(self.import_files)
        import_folder.clicked.connect(self.import_folder)
        self.sorting = QComboBox()
        self.sorting.addItems(["Name", "Type", "Recently modified"])
        self.sorting.currentTextChanged.connect(self.refresh_files)
        file_actions.addWidget(import_files)
        file_actions.addWidget(import_folder)
        file_actions.addWidget(QLabel("Sort"))
        file_actions.addWidget(self.sorting)
        file_actions.addStretch(1)
        file_actions.addWidget(QLabel(str(self.library_path)))
        files_layout.addLayout(file_actions)
        drop_target = FileDropTarget()
        drop_target.paths_dropped.connect(self._import_paths)
        files_layout.addWidget(drop_target)
        self.files_list = QVBoxLayout()
        self.files_list.setSpacing(6)
        files_host = QWidget()
        files_host.setLayout(self.files_list)
        files_scroll = QScrollArea()
        files_scroll.setWidgetResizable(True)
        files_scroll.setWidget(files_host)
        files_layout.addWidget(files_scroll, 1)
        preview_row = QHBoxLayout()
        self.preview_image = QLabel()
        self.preview_image.setFixedSize(150, 88)
        self.preview_image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_image.setStyleSheet("background:#242830;border-radius:6px;")
        self.preview_details = QLabel("Select Preview to inspect an item.")
        self.preview_details.setMinimumHeight(72)
        self.preview_details.setWordWrap(True)
        self.preview_details.setStyleSheet("color:#8fa9bd;")
        preview_row.addWidget(self.preview_image)
        preview_row.addWidget(self.preview_details, 1)
        files_layout.addLayout(preview_row)
        self.tabs.addTab(files_page, "My Files")

        games_page = QWidget()
        games_layout = QVBoxLayout(games_page)
        game_actions = QHBoxLayout()
        self.game_category = QComboBox()
        self.game_category.addItem("All categories")
        self.game_category.currentTextChanged.connect(self.refresh_games)
        add_game = QPushButton("Add installed game")
        add_game.setObjectName("accentButton")
        add_game.clicked.connect(self.add_game)
        game_actions.addWidget(add_game)
        game_actions.addWidget(self.game_category)
        game_actions.addWidget(
            QLabel("Games stay in their original location; HUMANITYOS saves a launcher shortcut.")
        )
        games_layout.addLayout(game_actions)
        self.games_list = QVBoxLayout()
        self.games_list.setSpacing(6)
        games_host = QWidget()
        games_host.setLayout(self.games_list)
        games_scroll = QScrollArea()
        games_scroll.setWidgetResizable(True)
        games_scroll.setWidget(games_host)
        games_layout.addWidget(games_scroll, 1)
        self.tabs.addTab(games_page, "My Games")
        self.refresh_files()
        self.refresh_games()

    def import_files(self) -> None:
        filenames, _ = QFileDialog.getOpenFileNames(
            self, "Import files into HUMANITYOS", str(Path.home())
        )
        self._import_paths([Path(filename) for filename in filenames])

    def import_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, "Import a folder into HUMANITYOS", str(Path.home())
        )
        if folder:
            self._import_paths([Path(folder)])

    def _import_paths(self, paths: list[Path]) -> None:
        imported = 0
        for source in paths:
            try:
                copy_into_library(source, self.library_path)
                imported += 1
            except (OSError, ValueError) as error:
                QMessageBox.warning(
                    self,
                    "Could not import item",
                    f"{source.name}\n\n{error}",
                )
        if imported:
            self.refresh_files()
            self.desktop.notify("Library updated", f"Imported {imported} item(s) into My Files.")

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event) -> None:
        paths = [
            Path(url.toLocalFile())
            for url in event.mimeData().urls()
            if url.isLocalFile()
        ]
        self._import_paths(paths)
        if paths:
            event.acceptProposedAction()
        else:
            event.ignore()

    def refresh_files(self, _sort: str = "") -> None:
        self._clear_layout(self.files_list)
        try:
            entries = list(self.library_path.iterdir())
            sort = self.sorting.currentText() if hasattr(self, "sorting") else "Name"
            if sort == "Recently modified":
                entries.sort(key=lambda path: path.stat().st_mtime, reverse=True)
            elif sort == "Type":
                entries.sort(key=lambda path: (path.suffix.casefold(), path.name.casefold()))
            else:
                entries.sort(key=lambda path: (not path.is_dir(), path.name.casefold()))
        except OSError as error:
            QMessageBox.warning(self, "My Files", str(error))
            return
        if not entries:
            self.files_list.addWidget(QLabel("No imported files yet. Choose Import files or Import folder."))
        for path in entries:
            row = QHBoxLayout()
            label = QLabel(f"{'Folder' if path.is_dir() else 'File'}  ·  {path.name}")
            label.setToolTip(str(path))
            open_button = QPushButton("Open")
            preview_button = QPushButton("Preview")
            open_with_button = QPushButton("Open with…")
            remove_button = QPushButton("Remove from library")
            open_button.clicked.connect(lambda _checked=False, target=path: self.open_file(target))
            preview_button.clicked.connect(
                lambda _checked=False, target=path: self.preview_file(target)
            )
            open_with_button.clicked.connect(
                lambda _checked=False, target=path: self.open_with(target)
            )
            remove_button.clicked.connect(lambda _checked=False, target=path: self.remove_file(target))
            row.addWidget(label, 1)
            row.addWidget(open_button)
            if path.is_file():
                row.addWidget(preview_button)
                row.addWidget(open_with_button)
            row.addWidget(remove_button)
            self.files_list.addLayout(row)
        self.files_list.addStretch(1)

    def open_file(self, path: Path) -> None:
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
            QMessageBox.warning(self, "My Files", f"Windows could not open {path.name}.")

    def preview_file(self, path: Path) -> None:
        if path.is_dir():
            self.preview_details.setText(f"Folder · {path.name}\n{path}")
            self.preview_image.clear()
            return
        image = QPixmap(str(path))
        if not image.isNull():
            self.preview_image.setPixmap(
                image.scaled(
                    self.preview_image.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
            self.preview_details.setText(f"{path.name} · {image.width()} × {image.height()}")
            return
        try:
            self.preview_image.clear()
            if path.suffix.casefold() in {".txt", ".md", ".py", ".log", ".csv", ".json"}:
                snippet = path.read_text(encoding="utf-8")[:1800]
                self.preview_details.setText(f"{path.name}\n{snippet or '(empty file)'}")
            else:
                info = path.stat()
                self.preview_details.setText(
                    f"{path.name} · {info.st_size:,} bytes · "
                    f"Modified {datetime.fromtimestamp(info.st_mtime):%Y-%m-%d %H:%M}"
                )
        except (OSError, UnicodeError) as error:
            QMessageBox.warning(self, "Preview unavailable", str(error))

    def open_with(self, path: Path) -> None:
        application, _ = QFileDialog.getOpenFileName(
            self,
            "Choose a Windows application",
            str(Path.home()),
            "Applications (*.exe)",
        )
        if not application:
            return
        from PySide6.QtCore import QProcess

        opened, _pid = QProcess.startDetached(application, [str(path)])
        if not opened:
            QMessageBox.warning(
                self, "Open with", f"Windows could not launch {Path(application).name}."
            )

    def remove_file(self, path: Path) -> None:
        answer = QMessageBox.question(
            self,
            "Remove from HUMANITYOS",
            f"Delete the imported copy of {path.name} from the HUMANITYOS library?\n"
            "The original source file is not affected.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()
        except OSError as error:
            QMessageBox.critical(self, "Cannot remove library item", str(error))
            return
        self.refresh_files()

    def add_game(self) -> None:
        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Choose an installed game's launcher",
            str(Path.home()),
            "Game launchers (*.exe *.lnk);;Applications (*.exe);;Shortcuts (*.lnk)",
        )
        if not filename:
            return
        game_path = Path(filename).resolve()
        if game_path.suffix.casefold() not in {".exe", ".lnk"} or not game_path.is_file():
            QMessageBox.warning(self, "My Games", "Choose an existing .exe game or .lnk shortcut.")
            return
        name, accepted = QInputDialog.getText(
            self, "Add game", "Name in My Games:", text=game_path.stem
        )
        if not accepted:
            return
        name = name.strip()
        if not name or len(name) > 100:
            QMessageBox.warning(self, "My Games", "Enter a game name between 1 and 100 characters.")
            return
        category, accepted = QInputDialog.getText(
            self, "Game category", "Category:", text="Games"
        )
        if not accepted:
            return
        category = category.strip()[:50] or "Games"
        cover_path, _ = QFileDialog.getOpenFileName(
            self, "Choose an optional game cover", str(Path.home()),
            "Images (*.png *.jpg *.jpeg *.bmp *.webp)",
        )
        self.database.add_library_game(
            self.profile_id, name, str(game_path), category, cover_path
        )
        self.refresh_games()

    def refresh_games(self, _category: str = "") -> None:
        self._clear_layout(self.games_list)
        games = self.database.library_games(self.profile_id)
        categories = sorted({str(game["category"]) for game in games}, key=str.casefold)
        selected = (
            self.game_category.currentText()
            if hasattr(self, "game_category")
            else "All categories"
        )
        selected_category = selected
        if hasattr(self, "game_category"):
            self.game_category.blockSignals(True)
            previous = selected if selected in {"All categories", *categories} else "All categories"
            self.game_category.clear()
            self.game_category.addItems(["All categories", *categories])
            self.game_category.setCurrentText(previous)
            self.game_category.blockSignals(False)
            selected_category = previous
        if selected_category != "All categories":
            games = [
                game for game in games
                if str(game["category"]) == selected_category
            ]
        for game in games:
            game_id = int(game["id"])
            name, path = str(game["name"]), Path(str(game["path"]))
            row = QHBoxLayout()
            status = "Ready" if path.is_file() else "Not found"
            last_played = str(game["last_played"] or "Never")
            label = QLabel(
                f"<b>{name}</b>  ·  {status}<br>"
                f"<span style='color:#8fa9bd'>{game['category']} · Last played: {last_played}</span>"
            )
            label.setToolTip(str(path))
            cover_path = Path(str(game["cover_path"] or ""))
            if cover_path.is_file():
                cover = QLabel()
                cover.setPixmap(
                    QPixmap(str(cover_path)).scaled(
                        60, 60, Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
                row.addWidget(cover)
            play = QPushButton("Play")
            remove = QPushButton("Remove")
            play.setEnabled(path.is_file())
            play.clicked.connect(
                lambda _checked=False, target=path, target_id=game_id: self.launch_game(target, target_id)
            )
            remove.clicked.connect(
                lambda _checked=False, target=game_id: self.remove_game(target)
            )
            row.addWidget(label, 1)
            row.addWidget(play)
            row.addWidget(remove)
            self.games_list.addLayout(row)
        if not self.games_list.count():
            self.games_list.addWidget(
                QLabel("No games added. Select the launcher for a game already installed on this PC.")
            )
        self.games_list.addStretch(1)

    def launch_game(self, path: Path, game_id: int) -> None:
        if path.suffix.casefold() == ".lnk":
            opened = QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
        else:
            from PySide6.QtCore import QProcess

            opened, _pid = QProcess.startDetached(str(path), [], str(path.parent))
        if not opened:
            QMessageBox.warning(self, "Could not launch game", f"Windows could not open {path}.")
            return
        self.database.mark_game_played(self.profile_id, game_id)
        self.refresh_games()

    def remove_game(self, game_id: int) -> None:
        self.database.remove_library_game(self.profile_id, game_id)
        self.refresh_games()

    @staticmethod
    def _clear_layout(layout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                LibraryApp._clear_layout(item.layout())
