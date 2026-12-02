from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import QProcess, Qt
from PySide6.QtGui import QKeySequence, QShortcut, QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QHBoxLayout,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)


class CommandInput(QLineEdit):
    def __init__(self, terminal: "TerminalSession"):
        super().__init__()
        self.terminal = terminal
        self.setPlaceholderText("Enter a command · ↑/↓ history · Ctrl+Shift+F search")

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Up:
            self.terminal.step_history(-1)
            return
        if event.key() == Qt.Key.Key_Down:
            self.terminal.step_history(1)
            return
        super().keyPressEvent(event)


class TerminalSession(QWidget):
    def __init__(self, desktop, shell: str):
        super().__init__()
        self.desktop = desktop
        self.shell = shell
        self.history: list[str] = []
        self.history_index = 0
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setUndoRedoEnabled(False)
        self.output.setStyleSheet(
            "font-family: Consolas, 'Cascadia Mono'; font-size: 10pt; padding: 12px;"
        )
        self.output.setContextMenuPolicy(Qt.ContextMenuPolicy.DefaultContextMenu)
        self.input = CommandInput(self)
        self.input.returnPressed.connect(self.execute)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Find in terminal output")
        self.search.returnPressed.connect(self.find_next)
        self.search.hide()
        find_next = QPushButton("Find next")
        find_next.clicked.connect(self.find_next)
        self.search.returnPressed.connect(self.find_next)
        search_row = QHBoxLayout()
        search_row.addWidget(self.search, 1)
        search_row.addWidget(find_next)
        self.find_row = QWidget()
        self.find_row.setLayout(search_row)
        self.find_row.hide()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.output, 1)
        layout.addWidget(self.find_row)
        layout.addWidget(self.input)

        self.process = QProcess(self)
        self.process.setWorkingDirectory(str(Path.home()))
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.SeparateChannels)
        self.process.readyReadStandardOutput.connect(self._read_stdout)
        self.process.readyReadStandardError.connect(self._read_stderr)
        self.process.finished.connect(self._finished)
        self.process.errorOccurred.connect(self._process_error)
        self._start_shell()

    def _start_shell(self) -> None:
        if os.name != "nt":
            self._append("The HUMANITYOS terminal currently requires Windows.\n")
            return
        if self.shell == "PowerShell":
            program = os.environ.get(
                "WINDIR", r"C:\Windows"
            ) + r"\System32\WindowsPowerShell\v1.0\powershell.exe"
            if not Path(program).is_file():
                program = "powershell.exe"
            arguments = ["-NoLogo", "-NoExit", "-NoProfile"]
        else:
            program = os.environ.get("COMSPEC", "cmd.exe")
            arguments = ["/Q", "/K"]
        self.process.start(program, arguments)
        self._append(
            f"HUMANITYOS Terminal · {self.shell} · signed-in Windows permissions\n"
            "No administrator elevation is used. Type `help` for HUMANITYOS commands.\n\n"
        )

    def execute(self) -> None:
        command = self.input.text().strip()
        if not command:
            return
        self.input.clear()
        self.history.append(command)
        self.history_index = len(self.history)
        normalized = command.casefold()
        if normalized in {"clear", "cls"}:
            if normalized == "clear":
                self.output.clear()
                return
        elif normalized == "help":
            self._append(
                "\nHUMANITYOS commands: help, clear, open <app>, apps, profile\n"
                "All other commands run in the selected native Windows shell.\n"
                "Use the shell's built-in help (for example, Get-Help or help).\n\n"
            )
            return
        elif normalized == "apps":
            self._append("\nInstalled HUMANITYOS apps: " + ", ".join(self.desktop.app_names()) + "\n\n")
            return
        elif normalized == "profile":
            self._append(f"\nSigned in as {self.desktop.profile.username}\n\n")
            return
        elif normalized.startswith("open "):
            app_id = command[5:].strip().casefold()
            if self.desktop.open_app(app_id):
                self._append(f"\nOpened {app_id}.\n\n")
            else:
                self._append(f"\nUnknown HUMANITYOS app: {app_id}\n\n")
            return
        if self.process.state() != QProcess.ProcessState.Running:
            self._append("\nThe command processor is not running. Start a new terminal tab.\n")
            return
        self._append(f"\n> {command}\n")
        encoding = "mbcs" if os.name == "nt" else "utf-8"
        self.process.write((command + "\r\n").encode(encoding, errors="replace"))

    def step_history(self, direction: int) -> None:
        if not self.history:
            return
        self.history_index = max(0, min(len(self.history), self.history_index + direction))
        value = self.history[self.history_index] if self.history_index < len(self.history) else ""
        self.input.setText(value)
        self.input.setCursorPosition(len(value))

    def toggle_search(self) -> None:
        visible = not self.find_row.isVisible()
        self.find_row.setVisible(visible)
        if visible:
            self.search.setFocus()
            self.search.selectAll()
        else:
            self.input.setFocus()

    def find_next(self) -> None:
        query = self.search.text()
        if not query:
            return
        cursor = self.output.textCursor()
        if not self.output.find(query):
            cursor.movePosition(QTextCursor.MoveOperation.Start)
            self.output.setTextCursor(cursor)
            self.output.find(query)

    def _decode(self, data) -> str:
        encoding = "mbcs" if os.name == "nt" else "utf-8"
        return bytes(data).decode(encoding, errors="replace")

    def _read_stdout(self) -> None:
        self._append(self._decode(self.process.readAllStandardOutput()))

    def _read_stderr(self) -> None:
        self._append(self._decode(self.process.readAllStandardError()))

    def _finished(self, exit_code: int, _status) -> None:
        self._append(f"\n[Shell exited with code {exit_code}]\n")

    def _process_error(self, _error) -> None:
        self._append(f"\n[Could not start shell: {self.process.errorString()}]\n")

    def _append(self, text: str) -> None:
        cursor = self.output.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.insertText(text)
        self.output.setTextCursor(cursor)
        self.output.ensureCursorVisible()

    def closeEvent(self, event) -> None:
        if self.process.state() != QProcess.ProcessState.NotRunning:
            self.process.terminate()
            if not self.process.waitForFinished(700):
                self.process.kill()
        super().closeEvent(event)


class TerminalApp(QWidget):
    def __init__(self, desktop):
        super().__init__()
        self.desktop = desktop
        layout = QVBoxLayout(self)
        toolbar = QHBoxLayout()
        self.shell_selector = QComboBox()
        self.shell_selector.addItems(["PowerShell", "Command Prompt"])
        toolbar.addWidget(self.shell_selector)
        new_tab = QPushButton("New tab")
        new_tab.clicked.connect(self.new_tab)
        toolbar.addWidget(new_tab)
        close_tab = QPushButton("Close tab")
        close_tab.clicked.connect(self.close_tab)
        toolbar.addWidget(close_tab)
        split_horizontal = QPushButton("Split right")
        split_horizontal.clicked.connect(lambda: self.split(Qt.Orientation.Horizontal))
        toolbar.addWidget(split_horizontal)
        split_vertical = QPushButton("Split down")
        split_vertical.clicked.connect(lambda: self.split(Qt.Orientation.Vertical))
        toolbar.addWidget(split_vertical)
        toolbar.addStretch(1)
        layout.addLayout(toolbar)
        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        layout.addWidget(self.tabs, 1)
        self.new_tab()
        for sequence, action in (
            ("Ctrl+Shift+T", self.new_tab),
            ("Ctrl+Shift+W", self.close_tab),
            ("Ctrl+Shift+F", self.toggle_search),
            ("Ctrl+Shift+D", lambda: self.split(Qt.Orientation.Horizontal)),
            ("Ctrl+Shift+E", lambda: self.split(Qt.Orientation.Vertical)),
            ("Ctrl+Tab", lambda: self.step_tab(1)),
            ("Ctrl+Shift+Tab", lambda: self.step_tab(-1)),
            ("Ctrl+Plus", lambda: self.zoom(1)),
            ("Ctrl+=", lambda: self.zoom(1)),
            ("Ctrl+-", lambda: self.zoom(-1)),
            ("Ctrl+0", self.reset_zoom),
            ("Ctrl+Shift+C", self.copy_selection),
            ("Ctrl+Shift+V", self.paste_input),
        ):
            shortcut = QShortcut(QKeySequence(sequence), self)
            shortcut.activated.connect(action)

    def new_tab(self) -> None:
        shell = self.shell_selector.currentText()
        session = TerminalSession(self.desktop, shell)
        index = self.tabs.addTab(session, shell)
        self.tabs.setCurrentIndex(index)
        session.input.setFocus()

    def close_tab(self, index: int | None = None) -> None:
        index = self.tabs.currentIndex() if index is None else index
        if index < 0:
            return
        page = self.tabs.widget(index)
        self.tabs.removeTab(index)
        for session in self._sessions(page):
            session.close()
        if page is not None:
            page.deleteLater()
        if self.tabs.count() == 0:
            self.new_tab()

    def split(self, orientation: Qt.Orientation) -> None:
        index = self.tabs.currentIndex()
        page = self.tabs.currentWidget()
        if index < 0 or page is None:
            return
        sessions = self._sessions(page)
        if not sessions:
            return
        shell = self.shell_selector.currentText()
        splitter = QSplitter(orientation)
        for session in sessions:
            splitter.addWidget(session)
        splitter.addWidget(TerminalSession(self.desktop, shell))
        tab_label = f"{sessions[0].shell} + {shell}"
        self.tabs.removeTab(index)
        if not isinstance(page, TerminalSession):
            page.deleteLater()
        self.tabs.insertTab(index, splitter, tab_label)
        self.tabs.setCurrentIndex(index)
        splitter.widget(splitter.count() - 1).input.setFocus()

    @staticmethod
    def _sessions(page) -> list[TerminalSession]:
        if isinstance(page, TerminalSession):
            return [page]
        if isinstance(page, QSplitter):
            return [
                session
                for index in range(page.count())
                for session in TerminalApp._sessions(page.widget(index))
            ]
        return []

    def current_session(self) -> TerminalSession | None:
        page = self.tabs.currentWidget()
        focus = QApplication.focusWidget()
        while focus is not None and focus is not page:
            if isinstance(focus, TerminalSession):
                return focus
            focus = focus.parentWidget()
        sessions = self._sessions(page)
        return sessions[0] if sessions else None

    def toggle_search(self) -> None:
        session = self.current_session()
        if session:
            session.toggle_search()

    def step_tab(self, direction: int) -> None:
        if self.tabs.count():
            self.tabs.setCurrentIndex((self.tabs.currentIndex() + direction) % self.tabs.count())

    def zoom(self, delta: int) -> None:
        session = self.current_session()
        if session is None:
            return
        font = session.output.font()
        font.setPointSize(max(7, min(30, font.pointSize() + delta)))
        session.output.setFont(font)

    def reset_zoom(self) -> None:
        session = self.current_session()
        if session:
            font = session.output.font()
            font.setPointSize(10)
            session.output.setFont(font)

    def copy_selection(self) -> None:
        session = self.current_session()
        if session:
            selected = session.output.textCursor().selectedText()
            if selected:
                QApplication.clipboard().setText(selected.replace("\u2029", "\n"))

    def paste_input(self) -> None:
        session = self.current_session()
        if session:
            session.input.insert(QApplication.clipboard().text())

    def closeEvent(self, event) -> None:
        for index in range(self.tabs.count()):
            for session in self._sessions(self.tabs.widget(index)):
                session.close()
        super().closeEvent(event)
