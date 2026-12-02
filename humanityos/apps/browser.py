from __future__ import annotations

from urllib.parse import quote_plus

from PySide6.QtCore import QUrl
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)
from PySide6.QtWebEngineCore import QWebEngineDownloadRequest, QWebEnginePage, QWebEngineProfile
from PySide6.QtWebEngineWidgets import QWebEngineView

from humanityos.core.paths import ensure_data_directory


def address_url(value: str) -> QUrl:
    text = value.strip()
    if not text:
        return QUrl("https://www.google.com")
    if any(character.isspace() for character in text):
        return QUrl("https://www.google.com/search?q=" + quote_plus(text))
    if "://" not in text:
        if "." not in text and text.casefold() not in {"localhost"}:
            return QUrl("https://www.google.com/search?q=" + quote_plus(text))
        text = "https://" + text
    url = QUrl(text)
    if (
        not url.isValid()
        or url.scheme().casefold() not in {"http", "https"}
        or url.userInfo()
    ):
        raise ValueError("Only public HTTP and HTTPS web addresses are supported.")
    return url


class BrowserApp(QWidget):
    def __init__(self, desktop):
        super().__init__()
        self.desktop = desktop
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        nav = QHBoxLayout()
        self.back = QPushButton("‹")
        self.forward = QPushButton("›")
        self.reload = QPushButton("↻")
        self.home = QPushButton("Home")
        self.address = QLineEdit()
        self.address.setPlaceholderText("Search or enter an address")
        self.go = QPushButton("Go")
        self.new_tab = QPushButton("+")
        self.add_bookmark = QPushButton("☆")
        self.bookmark_menu = QMenu(self)
        self.bookmark_button = QPushButton("Bookmarks")
        self.bookmark_button.setMenu(self.bookmark_menu)
        self.history_menu = QMenu(self)
        self.history_button = QPushButton("History")
        self.history_button.setMenu(self.history_menu)
        self.back.clicked.connect(lambda: self.current_view().back())
        self.forward.clicked.connect(lambda: self.current_view().forward())
        self.reload.clicked.connect(lambda: self.current_view().reload())
        self.home.clicked.connect(lambda: self.navigate("https://www.google.com"))
        self.go.clicked.connect(self.navigate_address)
        self.address.returnPressed.connect(self.navigate_address)
        self.new_tab.clicked.connect(lambda: self.add_tab())
        self.add_bookmark.clicked.connect(self.save_bookmark)
        self.bookmark_menu.aboutToShow.connect(self.populate_bookmarks)
        self.history_menu.aboutToShow.connect(self.populate_history)
        for widget in (
            self.back, self.forward, self.reload, self.home, self.address,
            self.go, self.add_bookmark, self.bookmark_button, self.history_button, self.new_tab,
        ):
            nav.addWidget(widget)
        nav.setStretch(4, 1)
        layout.addLayout(nav)
        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.tabs.currentChanged.connect(self.update_address)
        layout.addWidget(self.tabs, 1)
        data_path = ensure_data_directory() / f"browser-profile-{desktop.profile.profile_id}"
        data_path.mkdir(parents=True, exist_ok=True)
        self.profile = QWebEngineProfile(f"humanity-profile-{desktop.profile.profile_id}", self)
        self.profile.setPersistentStoragePath(str(data_path))
        self.profile.setCachePath(str(data_path / "cache"))
        self.profile.setPersistentCookiesPolicy(
            QWebEngineProfile.PersistentCookiesPolicy.ForcePersistentCookies
        )
        self.profile.downloadRequested.connect(self.download_requested)
        self.add_tab(QUrl("https://www.google.com"))

    def current_view(self) -> QWebEngineView:
        view = self.tabs.currentWidget()
        if not isinstance(view, QWebEngineView):
            raise RuntimeError("The active browser tab is unavailable.")
        return view

    def add_tab(self, url: QUrl | None = None) -> None:
        view = QWebEngineView()
        view.setPage(QWebEnginePage(self.profile, view))
        index = self.tabs.addTab(view, "New tab")
        self.tabs.setCurrentIndex(index)
        view.titleChanged.connect(lambda title, target=view: self.set_tab_title(target, title))
        view.urlChanged.connect(lambda _url, target=view: self.update_address_for(target))
        view.loadFinished.connect(lambda success, target=view: self.page_loaded(target, success))
        view.setUrl(url or QUrl("https://www.google.com"))

    def set_tab_title(self, view: QWebEngineView, title: str) -> None:
        index = self.tabs.indexOf(view)
        if index >= 0:
            self.tabs.setTabText(index, (title or "New tab")[:24])

    def update_address_for(self, view: QWebEngineView) -> None:
        if self.tabs.currentWidget() is view:
            self.address.setText(view.url().toString())

    def update_address(self, _index: int) -> None:
        view = self.tabs.currentWidget()
        if isinstance(view, QWebEngineView):
            self.address.setText(view.url().toString())

    def page_loaded(self, view: QWebEngineView, success: bool) -> None:
        if not success:
            self.desktop.notify("Browser", "This page could not be loaded.")
            return
        self.desktop.database.record_visit(
            self.desktop.profile.profile_id,
            view.url().toString(),
            view.title(),
        )

    def navigate_address(self) -> None:
        self.navigate(self.address.text())

    def navigate(self, value: str) -> None:
        try:
            url = address_url(value)
        except ValueError as error:
            QMessageBox.warning(self, "Browser", str(error))
            return
        self.current_view().setUrl(url)

    def close_tab(self, index: int) -> None:
        if self.tabs.count() == 1:
            self.current_view().setUrl(QUrl("about:blank"))
            return
        widget = self.tabs.widget(index)
        self.tabs.removeTab(index)
        widget.deleteLater()

    def save_bookmark(self) -> None:
        view = self.current_view()
        url = view.url().toString()
        if not url.startswith(("http://", "https://")):
            QMessageBox.information(self, "Bookmarks", "Only HTTP and HTTPS pages can be bookmarked.")
            return
        self.desktop.database.save_bookmark(
            self.desktop.profile.profile_id,
            url,
            view.title() or url,
        )
        self.desktop.notify("Browser", "Bookmark saved.")

    def populate_bookmarks(self) -> None:
        self.bookmark_menu.clear()
        rows = self.desktop.database.bookmarks(self.desktop.profile.profile_id)
        if not rows:
            self.bookmark_menu.addAction("No saved bookmarks").setEnabled(False)
            return
        for row in rows:
            action = QAction(str(row["title"] or row["url"]), self)
            action.triggered.connect(
                lambda _checked=False, target=str(row["url"]): self.navigate(target)
            )
            self.bookmark_menu.addAction(action)
        self.bookmark_menu.addSeparator()
        remove = self.bookmark_menu.addMenu("Remove bookmark")
        for row in rows:
            action = QAction(str(row["title"] or row["url"]), self)
            action.triggered.connect(
                lambda _checked=False, target=str(row["url"]): self.remove_bookmark(target)
            )
            remove.addAction(action)

    def remove_bookmark(self, url: str) -> None:
        self.desktop.database.delete_bookmark(self.desktop.profile.profile_id, url)

    def populate_history(self) -> None:
        self.history_menu.clear()
        rows = self.desktop.database.history(self.desktop.profile.profile_id)
        if not rows:
            self.history_menu.addAction("No browsing history").setEnabled(False)
            return
        for row in rows:
            title = str(row["title"] or row["url"])[:54]
            action = QAction(f"{title}  ·  {row['visited_at']}", self)
            action.triggered.connect(
                lambda _checked=False, target=str(row["url"]): self.navigate(target)
            )
            self.history_menu.addAction(action)
        self.history_menu.addSeparator()
        clear = self.history_menu.addAction("Clear browsing history")
        clear.triggered.connect(
            lambda: self.desktop.database.clear_history(self.desktop.profile.profile_id)
        )

    def download_requested(self, download: QWebEngineDownloadRequest) -> None:
        filename, _ = QFileDialog.getSaveFileName(
            self, "Save download", download.downloadFileName(), "All files (*)"
        )
        if not filename:
            download.cancel()
            return
        from pathlib import Path

        target = Path(filename)
        download.setDownloadDirectory(str(target.parent))
        download.setDownloadFileName(target.name)
        download.accept()
