from __future__ import annotations

import shutil
from pathlib import Path

from PySide6.QtCore import QDir, Qt
from PySide6.QtGui import QAction, QDesktopServices
from PySide6.QtWidgets import (
    QFileDialog,
    QFileSystemModel,
    QHBoxLayout,
    QInputDialog,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QTreeView,
    QVBoxLayout,
    QWidget,
)
from PySide6.QtCore import QUrl


class ExplorerApp(QWidget):
    def __init__(self, desktop):
        super().__init__()
        self.desktop = desktop
        self.copied_path: Path | None = None
        self.cut_mode = False
        layout = QVBoxLayout(self)
        toolbar = QHBoxLayout()
        home = QPushButton("Home")
        up = QPushButton("Up")
        self.path = QLineEdit(str(Path.home()))
        self.path.returnPressed.connect(self.navigate)
        go = QPushButton("Go")
        new_folder = QPushButton("New folder")
        home.clicked.connect(lambda: self.set_path(Path.home()))
        up.clicked.connect(self.go_up)
        go.clicked.connect(self.navigate)
        new_folder.clicked.connect(self.create_folder)
        toolbar.addWidget(home)
        toolbar.addWidget(up)
        toolbar.addWidget(self.path, 1)
        toolbar.addWidget(go)
        toolbar.addWidget(new_folder)
        layout.addLayout(toolbar)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Filter this folder by name")
        self.search.textChanged.connect(self.filter_items)
        layout.addWidget(self.search)
        self.model = QFileSystemModel(self)
        self.model.setFilter(QDir.Filter.AllEntries | QDir.Filter.NoDotAndDotDot)
        self.model.setRootPath(str(Path.home()))
        self.tree = QTreeView()
        self.tree.setModel(self.model)
        self.tree.setRootIndex(self.model.index(str(Path.home())))
        self.tree.setSortingEnabled(True)
        self.tree.sortByColumn(0, self.tree.header().sortIndicatorOrder())
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self.context_menu)
        self.tree.doubleClicked.connect(self.open_item)
        self.tree.setColumnWidth(0, 330)
        layout.addWidget(self.tree, 1)
        self.status = self.desktop.add_status_label(layout)
        self._refresh_status()

    def set_path(self, path: Path) -> None:
        if not path.exists() or not path.is_dir():
            QMessageBox.warning(self, "Explorer", "That folder does not exist or cannot be opened.")
            return
        normalized = path.resolve()
        self.path.setText(str(normalized))
        self.tree.setRootIndex(self.model.index(str(normalized)))
        self._refresh_status()

    def navigate(self) -> None:
        self.set_path(Path(self.path.text()).expanduser())

    def go_up(self) -> None:
        current = Path(self.path.text())
        parent = current.parent
        if parent != current:
            self.set_path(parent)

    def filter_items(self, query: str) -> None:
        if query.strip():
            self.model.setNameFilters([f"*{query.strip()}*"])
            self.model.setNameFilterDisables(False)
        else:
            self.model.setNameFilters([])

    def current_path(self) -> Path | None:
        index = self.tree.currentIndex()
        if not index.isValid():
            return None
        return Path(self.model.filePath(index.siblingAtColumn(0)))

    def open_item(self, index) -> None:
        path = Path(self.model.filePath(index.siblingAtColumn(0)))
        if path.is_dir():
            self.set_path(path)
        elif not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
            QMessageBox.warning(self, "Explorer", "Windows could not open this file.")

    def create_folder(self) -> None:
        name, accepted = QInputDialog.getText(self, "New folder", "Folder name:")
        if not accepted:
            return
        name = name.strip()
        if (
            not name
            or name in {".", ".."}
            or any(character in name for character in '<>:"/\\|?*')
            or any(ord(character) < 32 for character in name)
        ):
            QMessageBox.warning(self, "Explorer", "Enter a valid folder name.")
            return
        destination = Path(self.path.text()) / name
        try:
            destination.mkdir()
        except OSError as error:
            QMessageBox.critical(self, "Cannot create folder", str(error))
            return
        self._refresh_status()

    def context_menu(self, position) -> None:
        menu = QMenu(self)
        copy = QAction("Copy", self)
        cut = QAction("Cut", self)
        paste = QAction("Paste", self)
        rename = QAction("Rename", self)
        delete = QAction("Delete", self)
        properties = QAction("Properties", self)
        copy.triggered.connect(lambda: self.copy_selected(False))
        cut.triggered.connect(lambda: self.copy_selected(True))
        paste.triggered.connect(self.paste_selected)
        rename.triggered.connect(self.rename_selected)
        delete.triggered.connect(self.delete_selected)
        properties.triggered.connect(self.show_properties)
        menu.addAction(copy)
        menu.addAction(cut)
        menu.addAction(paste)
        menu.addSeparator()
        menu.addAction(rename)
        menu.addAction(delete)
        menu.addSeparator()
        menu.addAction(properties)
        menu.exec(self.tree.viewport().mapToGlobal(position))

    def copy_selected(self, cut: bool) -> None:
        path = self.current_path()
        if path is not None:
            self.copied_path = path
            self.cut_mode = cut
            self.status.setText(f"{'Cut' if cut else 'Copied'} {path.name}")

    def paste_selected(self) -> None:
        source = self.copied_path
        if source is None or not source.exists():
            QMessageBox.information(self, "Explorer", "Copy or cut a file first.")
            return
        destination = Path(self.path.text()) / source.name
        if source.resolve() == destination.resolve():
            QMessageBox.warning(self, "Explorer", "The source and destination are the same.")
            return
        if destination.exists():
            answer = QMessageBox.question(
                self, "Replace existing item", f"{destination.name} already exists. Replace it?"
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
            try:
                if destination.is_dir():
                    shutil.rmtree(destination)
                else:
                    destination.unlink()
            except OSError as error:
                QMessageBox.critical(self, "Cannot replace item", str(error))
                return
        try:
            if self.cut_mode:
                shutil.move(str(source), str(destination))
            elif source.is_dir():
                shutil.copytree(source, destination)
            else:
                shutil.copy2(source, destination)
        except OSError as error:
            QMessageBox.critical(self, "Cannot copy item", str(error))
            return
        if self.cut_mode:
            self.copied_path = None
        self._refresh_status()

    def rename_selected(self) -> None:
        path = self.current_path()
        if path is None:
            return
        name, accepted = QInputDialog.getText(self, "Rename", "New name:", text=path.name)
        if not accepted or not name.strip():
            return
        try:
            path.rename(path.with_name(name.strip()))
        except OSError as error:
            QMessageBox.critical(self, "Cannot rename item", str(error))

    def delete_selected(self) -> None:
        path = self.current_path()
        if path is None:
            return
        answer = QMessageBox.warning(
            self,
            "Delete item",
            f"Delete “{path.name}” permanently? This does not use the Recycle Bin.",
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
            QMessageBox.critical(self, "Cannot delete item", str(error))
        self._refresh_status()

    def show_properties(self) -> None:
        path = self.current_path()
        if path is None:
            return
        try:
            details = path.stat()
            QMessageBox.information(
                self,
                "Properties",
                f"Name: {path.name}\nPath: {path}\nType: {'Folder' if path.is_dir() else 'File'}\n"
                f"Size: {details.st_size:,} bytes\nModified: {details.st_mtime:.0f}",
            )
        except OSError as error:
            QMessageBox.critical(self, "Cannot read properties", str(error))

    def _refresh_status(self) -> None:
        try:
            count = sum(1 for _ in Path(self.path.text()).iterdir())
            self.status.setText(f"{count} items · {self.path.text()}")
        except OSError as error:
            self.status.setText(str(error))
