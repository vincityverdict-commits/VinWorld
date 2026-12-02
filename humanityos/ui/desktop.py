from __future__ import annotations


import logging
import os
import socket
from datetime import datetime
import json


import psutil
from PySide6.QtCore import QPoint, QMimeData, Qt, QTimer, QUrl
from PySide6.QtGui import (
   QColor,
   QDrag,
   QIcon,
   QKeySequence,
   QLinearGradient,
   QPainter,
   QPen,
   QPixmap,
   QContextMenuEvent,
   QShortcut,
)
from PySide6.QtWidgets import (
   QApplication,
   QCalendarWidget,
   QDialog,
   QFrame,
   QGridLayout,
   QHBoxLayout,
   QLabel,
   QLineEdit,
   QComboBox,
   QMenu,
   QMainWindow,
   QMdiArea,
   QMdiSubWindow,
   QMessageBox,
   QPushButton,
   QScrollArea,
   QSizePolicy,
   QTabWidget,
   QToolButton,
   QVBoxLayout,
   QWidget,
)
from PySide6.QtGui import QDesktopServices
from humanityos.core.database import Database, Profile
from humanityos.ui.icon import LineIcon
from humanityos.ui.theme import palette_for, register_system_fonts, stylesheet


logger = logging.getLogger("humanityos")


APP_CATALOG = (
   ("explorer", "HUMANITY Explorer", "Browse your Windows files and folders.", "files"),
   ("library", "My Library", "Import personal files and add installed games.", "files"),
   ("browser", "HUMANITY Browser", "Browse websites using QtWebEngine.", "browser"),
   ("tor_browser", "HUMANITYOS Tor Browser", "Open a separate browser through a verified local Tor service.", "browser"),
   ("terminal", "HUMANITY Terminal", "Run commands with your normal Windows permissions.", "terminal"),
   ("task_manager", "Task Manager", "Monitor system resources and processes.", "taskmanager"),
   ("settings", "System Settings", "Personalize your HUMANITYOS session.", "settings"),
   ("notes", "Text Editor", "Write and save plain-text documents.", "notes"),
   ("calculator", "Calculator", "Perform secure arithmetic.", "calculator"),
   ("calendar", "Calendar", "Create and manage profile events.", "calendar"),
   ("clock", "Clock", "Clock and stopwatch.", "calendar"),
   ("screenshot", "Screenshot & Annotator", "Capture, annotate, and save screenshots.", "image"),
   ("image_viewer", "Image Viewer", "Open and browse local images.", "image"),
   ("archive", "Archive Manager", "Create and safely extract ZIP files.", "files"),
   ("system_info", "System Information", "View hardware and Windows details.", "taskmanager"),
   ("network_manager", "Network Manager", "Inspect adapters and run DNS diagnostics.", "browser"),
   ("storage", "Storage Analysis", "Review mounted drive capacity and free space.", "files"),
   ("system_log", "System Logs", "View HUMANITYOS startup and runtime logs.", "taskmanager"),
   ("device_manager", "Device Manager", "Open the Windows Device Manager.", "settings"),
   ("security_center", "Security Center", "Open Windows Security settings.", "settings"),
   ("control_panel", "HUMANITY Control Panel", "Manage HUMANITYOS apps, appearance, and system links.", "settings"),
   ("app_store", "HUMANITY Store", "Manage built-in apps for this profile.", "browser"),
   ("media_player", "Media Player", "Play local audio and video.", "browser"),
   ("todo", "To-do List", "Keep a profile-specific checklist.", "notes"),
   ("paint", "Paint Studio", "Draw and save simple images.", "image"),
   ("sticky_notes", "Sticky Notes", "Create quick auto-saving notes.", "notes"),
   ("unit_converter", "Unit Converter", "Convert common measurements and temperatures.", "calculator"),
   ("music", "Music Player", "Build and play a local music library.", "browser"),
   ("snake", "Snake", "A classic arcade game.", "games"),
   ("game_2048", "2048", "Combine matching numbered tiles.", "games"),
   ("tictactoe", "Tic-Tac-Toe", "A two-player noughts and crosses game.", "games"),
   ("memory_match", "Memory Match", "Find all matching pairs.", "games"),
)


SHORTCUT_DEFAULTS = {
   "start": "Ctrl+Space",
   "terminal": "Ctrl+Alt+T",
   "next_window": "Ctrl+Tab",
   "new_desktop": "Ctrl+Alt+N",
   "next_desktop": "Ctrl+Alt+Right",
   "previous_desktop": "Ctrl+Alt+Left",
}


STORE_CATALOG = tuple(
   (app_id, title, description)
   for app_id, title, description, _icon in APP_CATALOG
   if app_id not in {"settings", "app_store"}
)




class LauncherButton(QToolButton):
   def __init__(self, desktop, app_id: str, icon_only: bool):
       super().__init__()
       self.desktop = desktop
       self.app_id = app_id
       item = next(item for item in desktop.app_catalog if item[0] == app_id)
       _id, title, description, icon_name = item
       self.setProperty("humanity-icon", icon_name)
       self.setIcon(desktop.icon(icon_name))
       self.setIconSize(desktop.icon_size(22))
       self.setToolTip(f"{title} · {description}")
       if icon_only:
           self.setFixedSize(44, 44)
       else:
           self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
           self.setText(title)
           self.setMinimumHeight(40)
           self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
       self.clicked.connect(lambda: self.desktop.open_app(self.app_id))
       self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
       self.customContextMenuRequested.connect(self.show_context_menu)


   def mousePressEvent(self, event) -> None:
       self._drag_origin = event.position().toPoint()
       super().mousePressEvent(event)


   def mouseMoveEvent(self, event) -> None:
       if not (event.buttons() & Qt.MouseButton.LeftButton) or not hasattr(self, "_drag_origin"):
           super().mouseMoveEvent(event)
           return
       if (event.position().toPoint() - self._drag_origin).manhattanLength() < QApplication.startDragDistance():
           super().mouseMoveEvent(event)
           return
       mime = QMimeData()
       mime.setData("application/x-humanityos-app", self.app_id.encode("utf-8"))
       drag = QDrag(self)
       drag.setMimeData(mime)
       drag.setPixmap(self.icon().pixmap(self.iconSize()))
       drag.exec(Qt.DropAction.CopyAction)


   def show_context_menu(self, position) -> None:
       menu = QMenu(self)
       open_action = menu.addAction("Open")
       details = menu.addAction("App details")
       selected = menu.exec(self.mapToGlobal(position))
       if selected is open_action:
           self.desktop.open_app(self.app_id)
       elif selected is details:
           QMessageBox.information(
               self,
               self.desktop.app_title(self.app_id),
               next(item[2] for item in self.desktop.app_catalog if item[0] == self.app_id),
           )




class StartPanel(QFrame):
   def __init__(self, desktop):
       super().__init__(desktop, Qt.WindowType.Popup)
       self.desktop = desktop
       self.setObjectName("startPanel")
       self.setFixedSize(560, 620)
       layout = QVBoxLayout(self)
       layout.setContentsMargins(22, 20, 22, 18)
       layout.setSpacing(12)
       self.search = QLineEdit()
       self.search.setPlaceholderText("Search apps and settings")
       self.search.textChanged.connect(self.render_apps)
       self.search.returnPressed.connect(self.launch_first_result)
       layout.addWidget(self.search)
       self.category = QComboBox()
       self.category.addItems(["All apps", "Productivity", "System", "Media", "Games"])
       self.category.currentTextChanged.connect(
           lambda _category: self.render_apps(self.search.text())
       )
       layout.addWidget(self.category)
       title_row = QHBoxLayout()
       title_row.addWidget(self._label("Pinned applications", "font-size: 13pt; font-weight: 650;"))
       title_row.addStretch(1)
       all_apps = QLabel("ALL APPLICATIONS")
       all_apps.setStyleSheet("color:#8fa9bd;font-size:8pt;letter-spacing:1px;")
       title_row.addWidget(all_apps)
       layout.addLayout(title_row)
       self.app_grid = QGridLayout()
       self.app_grid.setHorizontalSpacing(8)
       self.app_grid.setVerticalSpacing(8)
       grid_host = QWidget()
       grid_host.setLayout(self.app_grid)
       app_scroll = QScrollArea()
       app_scroll.setWidgetResizable(True)
       app_scroll.setFrameShape(QFrame.Shape.NoFrame)
       app_scroll.setWidget(grid_host)
       layout.addWidget(app_scroll, 1)
       heading = self._label("Recommended", "font-size: 12pt; font-weight: 650;")
       layout.addWidget(heading)
       self.recent_layout = QHBoxLayout()
       layout.addLayout(self.recent_layout)
       footer = QHBoxLayout()
       self.user = QPushButton()
       self.user.clicked.connect(self.desktop.lock_session)
       power = QPushButton("Exit HUMANITYOS")
       power.clicked.connect(self.desktop.request_exit)
       footer.addWidget(self.user)
       footer.addStretch(1)
       footer.addWidget(power)
       layout.addLayout(footer)
       self.render_apps()


   @staticmethod
   def _label(text: str, style: str) -> QLabel:
       label = QLabel(text)
       label.setStyleSheet(style)
       return label


   def render_apps(self, query: str = "") -> None:
       while self.app_grid.count():
           item = self.app_grid.takeAt(0)
           if item.widget():
               item.widget().deleteLater()
       matches = [
           item
           for item in self.desktop.app_catalog
           if self.desktop.is_app_enabled(item[0])
           and self._in_category(item[0])
           and (
               not query.strip()
               or query.casefold() in item[0].casefold()
               or query.casefold() in item[1].casefold()
               or query.casefold() in item[2].casefold()
           )
       ]
       for index, (app_id, name, _description, icon) in enumerate(matches):
           button = LauncherButton(self.desktop, app_id, icon_only=False)
           button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
           button.setText(name)
           button.setIcon(self.desktop.icon(icon))
           button.setIconSize(self.desktop.icon_size())
           button.setFixedSize(120, 83)
           button.clicked.disconnect()
           button.clicked.connect(lambda _checked=False, target=app_id: self.launch(target))
           button.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
           self.app_grid.addWidget(button, index // 4, index % 4)
       if not matches:
           empty = QLabel("No matching applications.")
           empty.setStyleSheet("color:#8fa9bd;")
           self.app_grid.addWidget(empty, 0, 0)
       self.user.setText(f"  {self.desktop.profile.username}  ·  Lock session")
       self.render_recent()


   def _in_category(self, app_id: str) -> bool:
       category = self.category.currentText()
       groups = {
           "Productivity": {
               "notes", "sticky_notes", "calendar", "todo", "calculator",
               "unit_converter", "paint",
           },
           "System": {
               "settings", "task_manager", "system_info", "network_manager",
               "storage", "system_log", "device_manager", "security_center",
               "control_panel", "terminal",
           },
           "Media": {
               "music", "media_player", "browser", "tor_browser", "screenshot", "image_viewer", "archive",
           },
           "Games": {
               "library", "snake", "game_2048", "tictactoe", "memory_match"
           },
       }
       return category == "All apps" or app_id in groups.get(category, set())


   def render_recent(self) -> None:
       while self.recent_layout.count():
           item = self.recent_layout.takeAt(0)
           if item.widget():
               item.widget().deleteLater()
       recent = [app_id for app_id in self.desktop.last_opened if self.desktop.is_app_enabled(app_id)][:4]
       if not recent:
           label = QLabel("Recently opened apps appear here.")
           label.setStyleSheet("color:#8fa9bd;")
           self.recent_layout.addWidget(label)
           return
       for app_id in recent:
           button = QPushButton(self.desktop.app_title(app_id).replace("HUMANITY ", ""))
           button.setMaximumWidth(145)
           button.clicked.connect(lambda _checked=False, target=app_id: self.launch(target))
           self.recent_layout.addWidget(button)


   def launch_first_result(self) -> None:
       query = self.search.text().casefold()
       if not query.strip():
           return
       match = next(
           (
               item
               for item in self.desktop.app_catalog
               if self.desktop.is_app_enabled(item[0])
               and (query in item[0].casefold() or query in item[1].casefold())
           ),
           None,
       )
       if match:
           self.launch(match[0])


   def launch(self, app_id: str) -> None:
       self.hide()
       self.desktop.open_app(app_id)




class NotificationCenter(QDialog):
   def __init__(self, desktop):
       super().__init__(desktop, Qt.WindowType.Popup)
       self.desktop = desktop
       self.setWindowTitle("Notifications")
       self.setMinimumSize(380, 420)
       self.setStyleSheet(stylesheet(desktop.preferences["theme"], desktop.preferences["accent"]))
       layout = QVBoxLayout(self)
       heading = QLabel("Notification center")
       heading.setStyleSheet("font-size: 16pt; font-weight: 650;")
       layout.addWidget(heading)
       scroll = QScrollArea()
       scroll.setWidgetResizable(True)
       body = QWidget()
       cards = QVBoxLayout(body)
       for row in desktop.database.notifications(desktop.profile.profile_id):
           card = QFrame()
           card.setObjectName("card")
           card_layout = QVBoxLayout(card)
           title = QLabel(str(row["title"]))
           title.setStyleSheet("font-weight:650;")
           detail = QLabel(f"{row['created_at']}\n{row['message']}")
           detail.setWordWrap(True)
           detail.setStyleSheet("color:#8fa9bd;")
           card_layout.addWidget(title)
           card_layout.addWidget(detail)
           cards.addWidget(card)
       if not cards.count():
           cards.addWidget(QLabel("You're all caught up."))
       cards.addStretch(1)
       scroll.setWidget(body)
       layout.addWidget(scroll, 1)




class QuickPanel(QDialog):
   def __init__(self, desktop):
       super().__init__(desktop, Qt.WindowType.Popup)
       self.desktop = desktop
       self.setFixedWidth(350)
       self.setStyleSheet(stylesheet(desktop.preferences["theme"], desktop.preferences["accent"]))
       layout = QVBoxLayout(self)
       heading = QLabel("Quick controls")
       heading.setStyleSheet("font-size: 15pt;font-weight:650;")
       layout.addWidget(heading)
       network = desktop.network_summary()
       label = QLabel(network)
       label.setWordWrap(True)
       layout.addWidget(label)
       open_network = QPushButton("Open Windows network settings")
       open_sound = QPushButton("Open Windows sound settings")
       open_network.clicked.connect(lambda: QDesktopServices.openUrl(QUrl("ms-settings:network")))
       open_sound.clicked.connect(lambda: QDesktopServices.openUrl(QUrl("ms-settings:sound")))
       layout.addWidget(open_network)
       layout.addWidget(open_sound)
       layout.addWidget(QLabel("Windows manages Wi-Fi, mobile data, and audio devices."))




class DesktopWindow(QMdiSubWindow):
   def __init__(self, app_id: str, title: str, widget: QWidget, desktop):
       super().__init__()
       self.app_id = app_id
       self.desktop = desktop
       self.app_widget = widget
       self.setWindowFlags(
           Qt.WindowType.SubWindow
           | Qt.WindowType.WindowTitleHint
           | Qt.WindowType.WindowSystemMenuHint
           | Qt.WindowType.WindowCloseButtonHint
           | Qt.WindowType.WindowMinimizeButtonHint
           | Qt.WindowType.WindowMaximizeButtonHint
       )
       container = QWidget(self)
       container_layout = QVBoxLayout(container)
       container_layout.setContentsMargins(0, 0, 0, 0)
       container_layout.setSpacing(0)
       title_bar = QWidget(container)
       title_bar.setObjectName("appTitleBar")
       title_layout = QHBoxLayout(title_bar)
       title_layout.setContentsMargins(12, 4, 6, 4)
       title_layout.setSpacing(6)
       title_label = QLabel(f"{title}  ·  HUMANITYOS")
       title_layout.addWidget(title_label, 1)
       self.minimize_button = QPushButton("−", title_bar)
       self.minimize_button.setObjectName("appWindowMinimize")
       self.minimize_button.setToolTip("Minimize")
       self.maximize_button = QPushButton("□", title_bar)
       self.maximize_button.setObjectName("appWindowMaximize")
       self.maximize_button.setToolTip("Maximize or restore")
       self.close_button = QPushButton("×", title_bar)
       self.close_button.setObjectName("appWindowClose")
       self.close_button.setToolTip("Close application")
       for button in (self.minimize_button, self.maximize_button, self.close_button):
           button.setFixedSize(36, 30)
           button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
           title_layout.addWidget(button)
       self.minimize_button.clicked.connect(self.showMinimized)
       self.maximize_button.clicked.connect(self._toggle_maximized)
       self.close_button.clicked.connect(self.close)
       container_layout.addWidget(title_bar)
       container_layout.addWidget(widget, 1)
       self.setWidget(container)
       self.setWindowTitle(f"{title}     •     HUMANITYOS")
       self.setMinimumSize(420, 300)
       self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
       self.setOption(QMdiSubWindow.SubWindowOption.RubberBandResize, True)


   def _toggle_maximized(self) -> None:
       if self.isMaximized():
           self.showNormal()
       else:
           self.showMaximized()


   def mouseReleaseEvent(self, event) -> None:
       super().mouseReleaseEvent(event)
       if event.button() != Qt.MouseButton.LeftButton:
           return
       area = self.desktop.mdi.viewport().rect()
       if self.y() <= 8:
           self.showMaximized()
       elif self.x() <= 8:
           self.setGeometry(0, 0, area.width() // 2, area.height())
       elif self.x() + self.width() >= area.width() - 8:
           self.setGeometry(area.width() // 2, 0, area.width() // 2, area.height())


   def closeEvent(self, event) -> None:
       if self.app_widget is not None and not self.app_widget.close():
           event.ignore()
           return
       event.accept()


class DesktopWindowManager(QMdiArea):
   def __init__(self, desktop):
       super().__init__(desktop)
       self.desktop = desktop
       self.setObjectName("desktopSurface")
       self.setViewMode(QMdiArea.ViewMode.SubWindowView)
       self.setActivationOrder(QMdiArea.WindowOrder.ActivationHistoryOrder)
       self.setOption(QMdiArea.AreaOption.DontMaximizeSubWindowOnActivation, True)
       self.setTabsMovable(True)
       self.setDocumentMode(True)
       self.setBackground(QColor(desktop.palette["desktop"]))
       self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
       self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
       self.setAcceptDrops(True)
       self.viewport().setAcceptDrops(True)


   def dragEnterEvent(self, event) -> None:
       if event.mimeData().hasFormat("application/x-humanityos-app"):
           event.acceptProposedAction()
       elif event.mimeData().hasUrls() and any(
           url.isLocalFile() for url in event.mimeData().urls()
       ):
           event.acceptProposedAction()
       else:
           super().dragEnterEvent(event)


   def dropEvent(self, event) -> None:
       if event.mimeData().hasUrls():
           paths = [
               Path(url.toLocalFile())
               for url in event.mimeData().urls()
               if url.isLocalFile()
           ]
           if paths and self.desktop.open_app("library"):
               library = next(
                   (
                       window.app_widget
                       for window in self.desktop.open_windows.values()
                       if window.app_id == "library"
                   ),
                   None,
               )
               if library is not None:
                   library._import_paths(paths)
                   event.acceptProposedAction()
               else:
                   event.ignore()
           else:
               event.ignore()
           return
       if event.mimeData().hasFormat("application/x-humanityos-app"):
           app_id = bytes(event.mimeData().data("application/x-humanityos-app")).decode("utf-8")
           if self.desktop.open_app(app_id):
               event.acceptProposedAction()
           else:
               event.ignore()
       else:
           super().dropEvent(event)


   def contextMenuEvent(self, event: QContextMenuEvent) -> None:
       menu = QMenu(self)
       refresh = menu.addAction("Refresh desktop")
       add_desktop = menu.addAction("New virtual desktop")
       settings = menu.addAction("System Settings")
       selected = menu.exec(event.globalPos())
       if selected is refresh:
           self.viewport().update()
       elif selected is add_desktop:
           self.desktop.add_virtual_desktop()
       elif selected is settings:
           self.desktop.open_app("settings")


   def paintEvent(self, event) -> None:
       super().paintEvent(event)
       painter = QPainter(self.viewport())
       painter.setRenderHint(QPainter.RenderHint.Antialiasing)
       bounds = self.viewport().rect()
       p = self.desktop.palette
       wallpaper = self.desktop.preferences.get("wallpaper", "soft")
       custom = self.desktop.preferences.get("wallpaper_path", "")
       if wallpaper == "custom" and custom:
           image = QPixmap(custom)
           if not image.isNull():
               painter.drawPixmap(bounds, image)
               return
       start = QColor(p["desktop"])
       end = QColor(p["background"])
       if wallpaper == "midnight":
           start, end = QColor("#050b14"), QColor("#101a2b")
       elif wallpaper == "aurora":
           start, end = QColor("#071a2b"), QColor("#0b2530")
       elif wallpaper == "soft":
           start, end = QColor("#263449"), QColor("#15171c")
       gradient = QLinearGradient(0, 0, bounds.width(), bounds.height())
       gradient.setColorAt(0, start)
       gradient.setColorAt(1, end)
       painter.fillRect(bounds, gradient)




class HumanityDesktop(QMainWindow):
   app_catalog = APP_CATALOG
   store_catalog = STORE_CATALOG


   def __init__(self, database: Database, profile: Profile):
       super().__init__()
       register_system_fonts()
       self.database = database
       self.profile = profile
       self.preferences = database.get_preferences(profile.profile_id)
       self.palette = palette_for(self.preferences["theme"], self.preferences["accent"])
       self.open_windows: dict[int, DesktopWindow] = {}
       self.running_buttons: dict[int, QToolButton] = {}
       self.window_areas: dict[int, DesktopWindowManager] = {}
       self.virtual_areas: list[DesktopWindowManager] = []
       self.last_opened = [
           app_id
           for app_id in self.preferences.get("recent_apps", "").split(",")
           if app_id in {item[0] for item in self.app_catalog}
       ][:6]
       self._running_counter = 0
       self._session_saved_for_exit = False
       self.setWindowTitle(f"HUMANITYOS 1.0 · {profile.username}")
       self.setMinimumSize(1040, 680)
       self.setStyleSheet(stylesheet(self.preferences["theme"], self.preferences["accent"]))
       self._build_ui()
       self.start_panel = StartPanel(self)
       self._bind_shortcuts()
       self._clock = QTimer(self)
       self._clock.timeout.connect(self.refresh_status)
       self._clock.start(2000)
       self.refresh_status()
       QTimer.singleShot(0, self.restore_session)


   def _build_ui(self) -> None:
       center = QWidget()
       center_layout = QVBoxLayout(center)
       center_layout.setContentsMargins(12, 12, 12, 10)
       center_layout.setSpacing(10)


       header = QFrame()
       header.setObjectName("card")
       header.setFixedHeight(78)
       header_layout = QHBoxLayout(header)
       header_layout.setContentsMargins(18, 8, 18, 8)
       logo = QLabel("H")
       logo.setObjectName("humanity-logo")
       logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
       logo.setFixedSize(44, 44)
       logo.setStyleSheet(
           f"background:{self.palette['accent']};color:{self.palette['background']};"
           "border-radius:9px;font-size:20pt;font-weight:700;"
       )
       header_layout.addWidget(logo)
       identity = QVBoxLayout()
       brand = QLabel("HUMANITYOS")
       brand.setStyleSheet("font-size:14pt;font-weight:650;letter-spacing:1px;")
       tagline = QLabel("A new desktop environment")
       tagline.setStyleSheet(f"color:{self.palette['muted']};font-size:9pt;")
       identity.addWidget(brand)
       identity.addWidget(tagline)
       header_layout.addLayout(identity)
       header_layout.addSpacing(20)
       separator = QFrame()
       separator.setFrameShape(QFrame.Shape.VLine)
       separator.setStyleSheet(f"color:{self.palette['border']};")
       header_layout.addWidget(separator)
       welcome = QVBoxLayout()
       self.greeting = QLabel()
       self.greeting.setStyleSheet("font-size:12pt;font-weight:600;")
       self.subtitle = QLabel("Your workspace, ready.")
       self.subtitle.setStyleSheet(f"color:{self.palette['muted']};font-size:9pt;")
       welcome.addWidget(self.greeting)
       welcome.addWidget(self.subtitle)
       header_layout.addLayout(welcome)
       header_layout.addStretch(1)
       self.header_status = QLabel()
       self.header_status.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
       self.header_status.setStyleSheet(f"color:{self.palette['muted']};font-size:9pt;")
       header_layout.addWidget(self.header_status)
       center_layout.addWidget(header)


       workspace = QWidget()
       workspace_layout = QHBoxLayout(workspace)
       workspace_layout.setContentsMargins(0, 0, 0, 0)
       workspace_layout.setSpacing(10)
       self.sidebar = QFrame()
       self.sidebar.setObjectName("card")
       self.sidebar.setFixedWidth(212)
       side_layout = QVBoxLayout(self.sidebar)
       side_layout.setContentsMargins(12, 14, 12, 12)
       side_layout.setSpacing(8)
       quick_title = QLabel("QUICK LAUNCH")
       quick_title.setStyleSheet(f"color:{self.palette['muted']};font-size:8pt;letter-spacing:1px;font-weight:700;")
       side_layout.addWidget(quick_title)
       quick_launch_labels = {
           "explorer": "File Explorer",
           "browser": "Browser",
           "terminal": "Terminal",
           "task_manager": "Task Manager",
           "notes": "Text Editor",
           "settings": "Settings",
       }
       for app_id, label in quick_launch_labels.items():
           button = self._launch_button(app_id, icon_only=False)
           button.setText(label)
           side_layout.addWidget(button)
       side_layout.addStretch(1)
       hint = QLabel("TIP\nCtrl + Space\nopens Start")
       hint.setStyleSheet(f"color:{self.palette['muted']};font-size:9pt;padding:8px;")
       side_layout.addWidget(hint)
       workspace_layout.addWidget(self.sidebar)
       self.workspaces = QTabWidget()
       self.workspaces.setDocumentMode(True)
       self.workspaces.setTabsClosable(True)
       self.workspaces.tabCloseRequested.connect(self.remove_virtual_desktop)
       self.workspaces.currentChanged.connect(self._workspace_changed)
       count = self._saved_workspace_count()
       for index in range(count):
           self._create_workspace(f"Desktop {index + 1}")
       try:
           active_desktop = int(self.preferences.get("active_desktop", "0"))
       except ValueError:
           active_desktop = 0
       if 0 <= active_desktop < self.workspaces.count():
           self.workspaces.setCurrentIndex(active_desktop)
       add_workspace = QToolButton()
       add_workspace.setText("+")
       add_workspace.setToolTip("Create virtual desktop")
       add_workspace.clicked.connect(self.add_virtual_desktop)
       self.workspaces.setCornerWidget(add_workspace, Qt.Corner.TopRightCorner)
       self.mdi = self.virtual_areas[0]
       workspace_layout.addWidget(self.workspaces, 1)
       self._workspace_changed(self.workspaces.currentIndex())
       center_layout.addWidget(workspace, 1)


       self.taskbar = QFrame()
       self.taskbar.setObjectName("taskbar")
       self.taskbar.setFixedHeight(64)
       task_layout = QHBoxLayout(self.taskbar)
       task_layout.setContentsMargins(12, 5, 12, 5)
       task_layout.setSpacing(7)
       self.start_button = QToolButton()
       self.start_button.setObjectName("accentButton")
       self.start_button.setProperty("humanity-icon", "start")
       self.start_button.setToolTip("Start · Ctrl+Space")
       self.start_button.setIcon(self.icon("start"))
       self.start_button.setIconSize(self.icon_size(24))
       self.start_button.setFixedSize(46, 44)
       self.start_button.clicked.connect(self.toggle_start)
       task_layout.addWidget(self.start_button)
       self.search = QLineEdit()
       self.search.setPlaceholderText("Search apps")
       self.search.setFixedWidth(190)
       self.search.returnPressed.connect(self.search_and_launch)
       task_layout.addWidget(self.search)
       self.taskbar_pins_layout = QHBoxLayout()
       self.taskbar_pins_layout.setSpacing(4)
       task_layout.addLayout(self.taskbar_pins_layout)
       self._rebuild_taskbar_pins()
       self.running_layout = QHBoxLayout()
       self.running_layout.setSpacing(4)
       task_layout.addLayout(self.running_layout)
       task_layout.addStretch(1)
       self.connection_button = QPushButton("Network")
       self.connection_button.clicked.connect(self.show_quick_panel)
       self.notice_button = QPushButton("Alerts")
       self.notice_button.clicked.connect(self.show_notifications)
       self.widgets_button = QPushButton("Widgets")
       self.widgets_button.clicked.connect(self.show_widgets)
       self.clock_button = QPushButton()
       self.clock_button.setMinimumWidth(118)
       self.clock_button.clicked.connect(self.show_clock)
       task_layout.addWidget(self.connection_button)
       task_layout.addWidget(self.widgets_button)
       task_layout.addWidget(self.notice_button)
       task_layout.addWidget(self.clock_button)
       center_layout.addWidget(self.taskbar)
       self.setCentralWidget(center)


   def _launch_button(self, app_id: str, icon_only: bool) -> QToolButton:
       return LauncherButton(self, app_id, icon_only)


   def _bind_shortcuts(self) -> None:
       actions = {
           "start": self.toggle_start,
           "terminal": lambda: self.open_app("terminal"),
           "next_window": self._activate_next_window,
           "new_desktop": self.add_virtual_desktop,
           "next_desktop": lambda: self._step_workspace(1),
           "previous_desktop": lambda: self._step_workspace(-1),
       }
       self.shortcuts = {}
       for name, action in actions.items():
           shortcut = QShortcut(
               QKeySequence(self.preferences.get(f"shortcut.{name}", SHORTCUT_DEFAULTS[name])),
               self,
           )
           shortcut.activated.connect(action)
           self.shortcuts[name] = shortcut


   def _activate_next_window(self) -> None:
       self.mdi.activateNextSubWindow()


   def _taskbar_app_ids(self) -> list[str]:
       enabled = {
           app_id
           for app_id, *_ in self.app_catalog
           if self.is_app_enabled(app_id)
       }
       saved = self.preferences.get(
           "taskbar_apps", "explorer,browser,terminal,notes,calculator"
       )
       return list(dict.fromkeys(
           app_id.strip()
           for app_id in saved.split(",")
           if app_id.strip() in enabled
       ))


   def _rebuild_taskbar_pins(self) -> None:
       while self.taskbar_pins_layout.count():
           item = self.taskbar_pins_layout.takeAt(0)
           if item.widget():
               item.widget().deleteLater()
       for app_id in self._taskbar_app_ids():
           self.taskbar_pins_layout.addWidget(self._launch_button(app_id, icon_only=True))


   def _saved_workspace_count(self) -> int:
       try:
           return min(5, max(1, int(self.preferences.get("virtual_desktop_count", "1"))))
       except ValueError:
           return 1


   def _create_workspace(self, name: str) -> DesktopWindowManager:
       area = DesktopWindowManager(self)
       area.subWindowActivated.connect(self._window_activated)
       self.virtual_areas.append(area)
       self.workspaces.addTab(area, name)
       return area


   def add_virtual_desktop(self) -> None:
       if self.workspaces.count() >= 5:
           QMessageBox.information(self, "Virtual desktops", "You can create up to five desktops.")
           return
       index = self.workspaces.count() + 1
       self._create_workspace(f"Desktop {index}")
       self.workspaces.setCurrentIndex(self.workspaces.count() - 1)
       self.update_preferences(virtual_desktop_count=str(self.workspaces.count()))


   def remove_virtual_desktop(self, index: int) -> None:
       if self.workspaces.count() <= 1:
           return
       area = self.virtual_areas[index]
       if area.subWindowList():
           QMessageBox.information(
               self, "Virtual desktops", "Close the applications on this desktop before removing it."
           )
           return
       self.virtual_areas.remove(area)
       self.workspaces.removeTab(index)
       area.deleteLater()
       self._rename_workspaces()
       self.update_preferences(virtual_desktop_count=str(self.workspaces.count()))


   def _rename_workspaces(self) -> None:
       for index in range(self.workspaces.count()):
           self.workspaces.setTabText(index, f"Desktop {index + 1}")


   def _workspace_changed(self, index: int) -> None:
       if 0 <= index < len(self.virtual_areas):
           self.mdi = self.virtual_areas[index]
       active = self.mdi.activeSubWindow()
       self._window_activated(active)


   def _step_workspace(self, direction: int) -> None:
       count = self.workspaces.count()
       if count:
           self.workspaces.setCurrentIndex((self.workspaces.currentIndex() + direction) % count)


   @staticmethod
   def icon_size(size: int = 26):
       from PySide6.QtCore import QSize


       return QSize(size, size)


   def icon(self, name: str) -> QIcon:
       icon = LineIcon(name, self.palette["accent"])
       pixmap = QPixmap(icon.size())
       pixmap.fill(Qt.GlobalColor.transparent)
       icon.render(pixmap)
       icon.deleteLater()
       return QIcon(pixmap)


   def app_title(self, app_id: str) -> str:
       return next((item[1] for item in self.app_catalog if item[0] == app_id), app_id)


   def app_names(self) -> list[str]:
       return [
           item[1]
           for item in self.app_catalog
           if self.is_app_enabled(item[0])
       ]


   def is_app_enabled(self, app_id: str) -> bool:
       return self.preferences.get(f"app.{app_id}.enabled", "true").casefold() == "true"


   def set_app_enabled(self, app_id: str, enabled: bool) -> None:
       self.update_preferences(**{f"app.{app_id}.enabled": str(enabled).lower()})
       if not enabled:
           for key, window in list(self.open_windows.items()):
               if window.app_id == app_id:
                   window.close()
       if hasattr(self, "start_panel"):
           self.start_panel.render_apps(self.start_panel.search.text())
       self._rebuild_taskbar_pins()


   def open_app(self, app_id: str) -> bool:
       if app_id not in {item[0] for item in self.app_catalog}:
           return False
       if app_id != "app_store" and not self.is_app_enabled(app_id):
           QMessageBox.information(self, self.app_title(app_id), "This app is not installed for this profile.")
           return False
       for window in self.open_windows.values():
           if window.app_id == app_id:
               key = int(window.property("humanity-window-id"))
               area = self.window_areas[key]
               self.workspaces.setCurrentWidget(area)
               self.activate_window(key)
               return True
       try:
           from humanityos.apps.factory import create_app


           widget = create_app(app_id, self)
       except (ImportError, RuntimeError, ValueError) as error:
           logger.exception("Could not start application %s", app_id)
           QMessageBox.critical(self, "Cannot open application", str(error))
           return False
       logger.info("Started application %s", app_id)
       window = DesktopWindow(app_id, self.app_title(app_id), widget, self)
       self._running_counter += 1
       key = self._running_counter
       window.setProperty("humanity-window-id", key)
       self.mdi.addSubWindow(window)
       self.open_windows[key] = window
       self.window_areas[key] = self.mdi
       button = QToolButton()
       button.setText(self.app_title(app_id).replace("HUMANITY ", ""))
       button.setToolTip(self.app_title(app_id))
       button.setCheckable(True)
       button.setMaximumWidth(150)
       button.clicked.connect(lambda _checked=False, target=key: self.activate_window(target))
       self.running_buttons[key] = button
       self.running_layout.addWidget(button)
       window.destroyed.connect(lambda _object=None, target=key: self._window_closed(target))
       position = len(self.open_windows) * 28
       window.resize(760, 520)
       window.move(80 + position, 55 + position)
       window.show()
       self.mdi.setActiveSubWindow(window)
       self.last_opened.insert(0, app_id)
       self.last_opened = self.last_opened[:6]
       if hasattr(self, "start_panel"):
           self.start_panel.render_recent()
       self.preferences["recent_apps"] = ",".join(self.last_opened)
       self.database.save_preferences(
           self.profile.profile_id, {"recent_apps": self.preferences["recent_apps"]}
       )
       return True


   def activate_window(self, key: int) -> None:
       window = self.open_windows.get(key)
       if window is None:
           return
       area = self.window_areas.get(key)
       if area is not None:
           self.workspaces.setCurrentWidget(area)
           self.mdi = area
       if window.isMinimized():
           window.showNormal()
       area = self.window_areas.get(key)
       if area is not None:
           area.setActiveSubWindow(window)
       window.raise_()


   def _window_activated(self, window: QMdiSubWindow | None) -> None:
       for key, button in self.running_buttons.items():
           button.setChecked(self.open_windows.get(key) is window)


   def _window_closed(self, key: int) -> None:
       self.open_windows.pop(key, None)
       self.window_areas.pop(key, None)
       button = self.running_buttons.pop(key, None)
       if button is not None:
           self.running_layout.removeWidget(button)
           button.deleteLater()


   def toggle_start(self) -> None:
       if self.start_panel.isVisible():
           self.start_panel.hide()
           return
       self.start_panel.render_apps()
       self.last_opened = [
           app_id
           for app_id in self.preferences.get("recent_apps", "").split(",")
           if app_id in {item[0] for item in self.app_catalog}
       ][:6]
       self.start_panel.render_recent()
       self.start_panel.adjustSize()
       point = self.taskbar.mapToGlobal(QPoint(self.taskbar.width() // 2, 0))
       width, height = self.start_panel.width(), self.start_panel.height()
       screen = QApplication.screenAt(point)
       if screen is None:
           screen = QApplication.primaryScreen()
       if screen is not None:
           area = screen.availableGeometry()
           x = max(area.left() + 8, min(point.x() - width // 2, area.right() - width - 8))
           y = max(area.top() + 8, point.y() - height - 12)
           self.start_panel.move(x, y)
       self.start_panel.show()
       self.start_panel.raise_()
       self.start_panel.search.setFocus()


   def search_and_launch(self) -> None:
       query = self.search.text().strip().casefold()
       if not query:
           self.toggle_start()
           return
       match = next(
           (
               item[0]
               for item in self.app_catalog
               if self.is_app_enabled(item[0])
               and (query in item[0].casefold() or query in item[1].casefold() or query in item[2].casefold())
           ),
           None,
       )
       if match:
           self.open_app(match)
       else:
           QMessageBox.information(self, "Search", f"No app matches “{query}”.")


   def show_quick_panel(self) -> None:
       dialog = QuickPanel(self)
       dialog.adjustSize()
       point = self.taskbar.mapToGlobal(QPoint(self.taskbar.width() - dialog.width() - 30, -dialog.height() - 10))
       dialog.move(point)
       dialog.exec()


   def show_widgets(self) -> None:
       from humanityos.ui.widgets import DesktopWidgets


       dialog = DesktopWidgets(self)
       dialog.adjustSize()
       point = self.taskbar.mapToGlobal(
           QPoint(self.taskbar.width() - dialog.width() - 230, -dialog.height() - 8)
       )
       dialog.move(point)
       dialog.exec()


   def show_notifications(self) -> None:
       dialog = NotificationCenter(self)
       dialog.adjustSize()
       point = self.taskbar.mapToGlobal(QPoint(self.taskbar.width() - dialog.width() - 10, -dialog.height() - 8))
       dialog.move(point)
       dialog.exec()


   def show_clock(self) -> None:
       dialog = QDialog(self, Qt.WindowType.Popup)
       dialog.setStyleSheet(stylesheet(self.preferences["theme"], self.preferences["accent"]))
       layout = QVBoxLayout(dialog)
       layout.addWidget(QLabel(datetime.now().strftime("%A, %B %d")))
       calendar = QCalendarWidget()
       calendar.setMinimumSize(320, 245)
       layout.addWidget(calendar)
       button = QPushButton("Open calendar")
       button.clicked.connect(lambda: (dialog.accept(), self.open_app("calendar")))
       layout.addWidget(button)
       dialog.adjustSize()
       dialog.move(self.taskbar.mapToGlobal(QPoint(self.taskbar.width() - dialog.width() - 8, -dialog.height() - 8)))
       dialog.exec()


   def notify(self, title: str, message: str) -> None:
       self.database.add_notification(self.profile.profile_id, title, message)


   def network_summary(self) -> str:
       try:
           adapters = [
               name
               for name, state in psutil.net_if_stats().items()
               if state.isup and name.casefold() not in {"lo", "loopback"}
           ]
           addresses = []
           for _, entries in psutil.net_if_addrs().items():
               addresses.extend(
                   entry.address
                   for entry in entries
                   if entry.family == socket.AF_INET and not entry.address.startswith("127.")
               )
           return (
               "Connected adapters: " + (", ".join(adapters) if adapters else "none detected")
               + "\nLocal IPv4: " + (", ".join(addresses) if addresses else "not available")
           )
       except (OSError, psutil.Error) as error:
           return f"Network status unavailable: {error}"


   def refresh_status(self) -> None:
       now = datetime.now()
       self.clock_button.setText(now.strftime("%H:%M\n%d %b %Y"))
       self.greeting.setText(f"Welcome back, {self.profile.username}")
       try:
           cpu = psutil.cpu_percent()
           memory = psutil.virtual_memory().percent
           network = self.network_summary().splitlines()[0]
           self.header_status.setText(f"{now.strftime('%A, %B %d')}   ·   CPU {cpu:.0f}%   ·   RAM {memory:.0f}%\n{network}")
           self.connection_button.setText("Connected" if "none detected" not in network else "Offline")
       except psutil.Error as error:
           self.header_status.setText(f"System metrics unavailable: {error}")


   def add_status_label(self, layout) -> QLabel:
       label = QLabel()
       label.setWordWrap(True)
       label.setStyleSheet(f"color:{self.palette['muted']};")
       layout.addWidget(label)
       return label


   def update_preferences(self, **changes: str) -> None:
       known = {
           "theme",
           "accent",
           "wallpaper",
           "wallpaper_path",
           "last_directory",
           "virtual_desktop_count",
           "taskbar_apps",
           "active_desktop",
           "window_layout",
           "recent_apps",
           "weather_city",
       }
       shortcut_keys = {f"shortcut.{name}" for name in SHORTCUT_DEFAULTS}
       if any(
           key not in known
           and key not in shortcut_keys
           and not key.startswith("app.")
           for key in changes
       ):
           raise ValueError("Unsupported preference.")
       if "taskbar_apps" in changes:
           ids = [app_id.strip() for app_id in changes["taskbar_apps"].split(",") if app_id.strip()]
           catalog_ids = {item[0] for item in self.app_catalog}
           if len(ids) > 8 or len(ids) != len(set(ids)) or any(app_id not in catalog_ids for app_id in ids):
               raise ValueError("Choose up to eight distinct HUMANITYOS apps for the taskbar.")
       if "theme" in changes and changes["theme"] not in {"dark", "light"}:
           raise ValueError("Choose either the dark or light appearance.")
       if "accent" in changes and not QColor(changes["accent"]).isValid():
           raise ValueError("Accent must be a valid color.")
       if "wallpaper" in changes and changes["wallpaper"] not in {
           "soft", "midnight", "aurora", "custom"
       }:
           raise ValueError("Choose a supported wallpaper.")
       if "virtual_desktop_count" in changes:
           try:
               count = int(changes["virtual_desktop_count"])
           except ValueError as error:
               raise ValueError("Virtual desktop count must be between one and five.") from error
           if not 1 <= count <= 5:
               raise ValueError("Virtual desktop count must be between one and five.")
       for key, value in changes.items():
           if key.startswith("app."):
               app_id = key[4:-8] if key.endswith(".enabled") else ""
               if (
                   app_id not in {item[0] for item in self.app_catalog}
                   or value.casefold() not in {"true", "false"}
               ):
                   raise ValueError("Invalid app preference.")
       if "weather_city" in changes:
           changes["weather_city"] = changes["weather_city"].strip()
           if len(changes["weather_city"]) > 100:
               raise ValueError("Enter a city name under 100 characters.")
       if any(key in shortcut_keys and not value.strip() for key, value in changes.items()):
           raise ValueError("Keyboard shortcuts cannot be empty.")
       updated = {**self.preferences, **changes}
       palette = palette_for(updated.get("theme", "dark"), updated.get("accent"))
       self.database.save_preferences(self.profile.profile_id, changes)
       self.preferences = updated
       self.palette = palette
       self.setStyleSheet(stylesheet(updated["theme"], updated["accent"]))
       for area in self.virtual_areas:
           area.viewport().update()
       if hasattr(self, "start_panel"):
           self.start_panel.setStyleSheet(stylesheet(updated["theme"], updated["accent"]))
           self.start_panel.render_apps(self.start_panel.search.text())
       for window in self.open_windows.values():
           window.app_widget.style().unpolish(window.app_widget)
           window.app_widget.style().polish(window.app_widget)
           window.app_widget.update()
       for button in self.findChildren(QToolButton):
           name = button.property("humanity-icon")
           if name:
               button.setIcon(self.icon(str(name)))
       if "taskbar_apps" in changes:
           self._rebuild_taskbar_pins()
       for name, shortcut in self.shortcuts.items():
           preference = f"shortcut.{name}"
           if preference in changes:
               shortcut.setKey(QKeySequence(changes[preference]))
       self.findChild(QLabel, "humanity-logo").setStyleSheet(
           f"background:{self.palette['accent']};color:{self.palette['background']};"
           "border-radius:9px;font-size:20pt;font-weight:700;"
       )
       self.refresh_status()


   def lock_session(self) -> None:
       self.save_session()
       self._session_saved_for_exit = True
       from humanityos.ui.login import LoginDialog


       self.start_panel.hide()
       self.hide()
       for window in list(self.open_windows.values()):
           if not window.close():
               self._session_saved_for_exit = False
               self.showMaximized()
               return
       dialog = LoginDialog(self.database)
       if dialog.exec() != QDialog.DialogCode.Accepted or dialog.profile is None:
           self.close()
           return
       self.profile = dialog.profile
       self._session_saved_for_exit = False
       self.preferences = self.database.get_preferences(self.profile.profile_id)
       self.palette = palette_for(self.preferences["theme"], self.preferences["accent"])
       self.setWindowTitle(f"HUMANITYOS 1.0 · {self.profile.username}")
       self.setStyleSheet(stylesheet(self.preferences["theme"], self.preferences["accent"]))
       for area in self.virtual_areas:
           self.workspaces.removeTab(0)
           area.deleteLater()
       self.virtual_areas.clear()
       for index in range(self._saved_workspace_count()):
           self._create_workspace(f"Desktop {index + 1}")
       try:
           active_desktop = int(self.preferences.get("active_desktop", "0"))
       except ValueError:
           active_desktop = 0
       if 0 <= active_desktop < self.workspaces.count():
           self.workspaces.setCurrentIndex(active_desktop)
       self.mdi = self.virtual_areas[self.workspaces.currentIndex()]
       self._workspace_changed(self.workspaces.currentIndex())
       self.last_opened = [
           app_id
           for app_id in self.preferences.get("recent_apps", "").split(",")
           if app_id in {item[0] for item in self.app_catalog}
       ][:6]
       for area in self.virtual_areas:
           area.viewport().update()
       self.start_panel.setStyleSheet(stylesheet(self.preferences["theme"], self.preferences["accent"]))
       self.start_panel.render_apps()
       self.start_panel.user.setText(f"  {self.profile.username}  ·  Lock session")
       self._rebuild_taskbar_pins()
       for name, shortcut in self.shortcuts.items():
           shortcut.setKey(
               QKeySequence(self.preferences.get(f"shortcut.{name}", SHORTCUT_DEFAULTS[name]))
           )
       self.showMaximized()
       self.refresh_status()
       QTimer.singleShot(0, self.restore_session)


   def save_session(self) -> None:
       windows = []
       for key, window in self.open_windows.items():
           area = self.window_areas.get(key)
           if area is None:
               continue
           geometry = window.normalGeometry() if window.isMaximized() else window.geometry()
           windows.append(
               {
                   "app_id": window.app_id,
                   "desktop": self.virtual_areas.index(area),
                   "geometry": [
                       geometry.x(),
                       geometry.y(),
                       max(420, geometry.width()),
                       max(300, geometry.height()),
                   ],
                   "maximized": window.isMaximized(),
               }
           )
       saved = {
           "window_layout": json.dumps(windows),
           "active_desktop": str(max(0, self.workspaces.currentIndex())),
       }
       self.database.save_preferences(self.profile.profile_id, saved)
       self.preferences.update(saved)


   def restore_session(self) -> None:
       raw = self.preferences.get("window_layout", "[]")
       try:
           windows = json.loads(raw)
       except (json.JSONDecodeError, TypeError):
           logger.warning("Ignoring malformed saved window layout for profile %s", self.profile.profile_id)
           return
       if not isinstance(windows, list):
           logger.warning("Ignoring invalid saved window layout for profile %s", self.profile.profile_id)
           return
       known = {item[0] for item in self.app_catalog}
       for saved in windows[:24]:
           if not isinstance(saved, dict):
               continue
           app_id = saved.get("app_id")
           desktop_index = saved.get("desktop")
           geometry = saved.get("geometry")
           if (
               app_id not in known
               or not self.is_app_enabled(app_id)
               or type(desktop_index) is not int
               or not 0 <= desktop_index < len(self.virtual_areas)
               or not isinstance(geometry, list)
               or len(geometry) != 4
               or any(type(value) is not int for value in geometry)
           ):
               continue
           self.workspaces.setCurrentIndex(desktop_index)
           if not self.open_app(app_id):
               continue
           window = next(
               (
                   candidate
                   for candidate in self.open_windows.values()
                   if candidate.app_id == app_id
               ),
               None,
           )
           if window is None:
               continue
           area = self.virtual_areas[desktop_index]
           x, y, width, height = geometry
           width = max(420, min(width, 2400))
           height = max(300, min(height, 1600))
           viewport = area.viewport().size()
           x = max(0, min(x, max(0, viewport.width() - width)))
           y = max(0, min(y, max(0, viewport.height() - height)))
           window.setGeometry(x, y, width, height)
           if saved.get("maximized") is True:
               window.showMaximized()
       try:
           active = int(self.preferences.get("active_desktop", "0"))
       except ValueError:
           active = 0
       if 0 <= active < self.workspaces.count():
           self.workspaces.setCurrentIndex(active)
       self._workspace_changed(self.workspaces.currentIndex())


   def request_exit(self) -> None:
       self.start_panel.hide()
       answer = QMessageBox.question(
           self,
           "Exit HUMANITYOS",
           "Close your HUMANITYOS desktop session? Windows will remain running.",
           QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
           QMessageBox.StandardButton.Cancel,
       )
       if answer == QMessageBox.StandardButton.Yes:
           self.close()


   def open_windows_settings(self, setting: str) -> bool:
       return QDesktopServices.openUrl(QUrl(f"ms-settings:{setting}"))


   def showEvent(self, event) -> None:
       super().showEvent(event)
       if not self.isMaximized():
           self.showMaximized()


   def closeEvent(self, event) -> None:
       if not self._session_saved_for_exit:
           self.save_session()
       for window in list(self.open_windows.values()):
           if not window.close():
               event.ignore()
               return
       event.accept()
