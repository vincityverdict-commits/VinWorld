from __future__ import annotations

from PySide6.QtWidgets import QWidget

from humanityos.apps.browser import BrowserApp
from humanityos.apps.calculator import CalculatorApp
from humanityos.apps.calendar import CalendarApp
from humanityos.apps.clock import ClockApp
from humanityos.apps.control_panel import ControlPanelApp
from humanityos.apps.explorer import ExplorerApp
from humanityos.apps.games import create_game
from humanityos.apps.library import LibraryApp
from humanityos.apps.music import MusicPlayerApp
from humanityos.apps.notes import NotesApp
from humanityos.apps.network import NetworkManagerApp
from humanityos.apps.settings import SettingsApp
from humanityos.apps.storage import StorageAnalyzerApp
from humanityos.apps.system_log import SystemLogApp
from humanityos.apps.system_info import SystemInfoApp
from humanityos.apps.task_manager import TaskManagerApp
from humanityos.apps.terminal import TerminalApp
from humanityos.apps.tor_browser import TorBrowserLauncher
from humanityos.apps.todo import TodoApp
from humanityos.apps.paint import PaintApp
from humanityos.apps.sticky_notes import StickyNotesApp
from humanityos.apps.unit_converter import UnitConverterApp
from humanityos.apps.windows_tools import device_manager, security_center
from humanityos.apps.tools import (
    AppStoreApp,
    ArchiveApp,
    ImageViewerApp,
    MediaPlayerApp,
    ScreenshotApp,
)

APP_FACTORIES = {
    "explorer": ExplorerApp,
    "library": LibraryApp,
    "browser": BrowserApp,
    "terminal": TerminalApp,
    "tor_browser": TorBrowserLauncher,
    "task_manager": TaskManagerApp,
    "settings": SettingsApp,
    "notes": NotesApp,
    "calculator": CalculatorApp,
    "calendar": CalendarApp,
    "clock": ClockApp,
    "screenshot": ScreenshotApp,
    "image_viewer": ImageViewerApp,
    "archive": ArchiveApp,
    "system_info": SystemInfoApp,
    "network_manager": NetworkManagerApp,
    "storage": StorageAnalyzerApp,
    "system_log": SystemLogApp,
    "device_manager": device_manager,
    "security_center": security_center,
    "control_panel": ControlPanelApp,
    "app_store": AppStoreApp,
    "media_player": MediaPlayerApp,
    "music": MusicPlayerApp,
    "todo": TodoApp,
    "paint": PaintApp,
    "sticky_notes": StickyNotesApp,
    "unit_converter": UnitConverterApp,
    "snake": lambda desktop: create_game(desktop, "snake"),
    "game_2048": lambda desktop: create_game(desktop, "game_2048"),
    "tictactoe": lambda desktop: create_game(desktop, "tictactoe"),
    "memory_match": lambda desktop: create_game(desktop, "memory_match"),
}


def create_app(app_id: str, desktop) -> QWidget:
    if app_id not in APP_FACTORIES:
        raise ValueError(f"Unknown HUMANITYOS application: {app_id}")
    try:
        return APP_FACTORIES[app_id](desktop)
    except ImportError as error:
        raise RuntimeError(
            f"Cannot start {app_id}; install the project dependencies from requirements.txt. {error}"
        ) from error
