from __future__ import annotations

import json
import os
import re
import socket
import ssl
import sys
from pathlib import Path
from urllib.parse import quote_plus

from PySide6.QtCore import QProcess, QThread, QUrl, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

TOR_CHECK_HOST = "check.torproject.org"
TOR_CHECK_PATH = "/api/ip"
SUPPORTED_TOR_PORTS = (9050, 9150)


def is_loopback_socks_available(port: int, timeout: float = 0.3) -> bool:
    if type(port) is not int or not 1 <= port <= 65535:
        return False
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=timeout):
            return True
    except OSError:
        return False


def verify_tor_socks(port: int, timeout: float = 10.0) -> tuple[bool, str]:
    if type(port) is not int or not 1 <= port <= 65535:
        return False, "Invalid local SOCKS port."
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=timeout) as connection:
            connection.settimeout(timeout)
            connection.sendall(b"\x05\x01\x00")
            if connection.recv(2) != b"\x05\x00":
                return False, "The local service did not accept unauthenticated SOCKS5."
            host = TOR_CHECK_HOST.encode("ascii")
            connection.sendall(
                b"\x05\x01\x00\x03"
                + bytes((len(host),))
                + host
                + (443).to_bytes(2, "big")
            )
            header = _recv_exact(connection, 4)
            if header[0] != 5 or header[1] != 0:
                return False, "The local SOCKS service could not connect through Tor."
            address_type = header[3]
            if address_type == 1:
                _recv_exact(connection, 4)
            elif address_type == 3:
                length = _recv_exact(connection, 1)[0]
                _recv_exact(connection, length)
            elif address_type == 4:
                _recv_exact(connection, 16)
            else:
                return False, "The local SOCKS service returned an invalid response."
            _recv_exact(connection, 2)

            context = ssl.create_default_context()
            with context.wrap_socket(connection, server_hostname=TOR_CHECK_HOST) as secured:
                secured.sendall(
                    f"GET {TOR_CHECK_PATH} HTTP/1.1\r\n"
                    f"Host: {TOR_CHECK_HOST}\r\n"
                    "Accept: application/json\r\n"
                    "Connection: close\r\n\r\n".encode("ascii")
                )
                response = _read_http_response(secured)
        payload = json.loads(response.decode("utf-8"))
    except (OSError, ssl.SSLError, ValueError, UnicodeError, json.JSONDecodeError) as error:
        return False, f"Could not verify the Tor connection: {error}"
    if not isinstance(payload, dict) or payload.get("IsTor") is not True:
        return False, "The local SOCKS service is not verified as a Tor exit connection."
    return True, "Tor connection verified."


def _recv_exact(connection: socket.socket, length: int) -> bytes:
    chunks = bytearray()
    while len(chunks) < length:
        chunk = connection.recv(length - len(chunks))
        if not chunk:
            raise OSError("The SOCKS connection closed unexpectedly.")
        chunks.extend(chunk)
    return bytes(chunks)


def _read_http_response(connection: ssl.SSLSocket) -> bytes:
    stream = connection.makefile("rb")
    try:
        status = stream.readline(4096)
        status_parts = status.split(b" ", 2)
        if (
            not status.startswith(b"HTTP/")
            or len(status_parts) < 2
            or status_parts[1] != b"200"
        ):
            raise ValueError("Tor verification service returned an unexpected HTTP status.")
        headers: dict[bytes, bytes] = {}
        while True:
            line = stream.readline(8192)
            if line in {b"\r\n", b"\n", b""}:
                break
            if b":" in line:
                key, value = line.split(b":", 1)
                headers[key.strip().lower()] = value.strip().lower()
        body = stream.read(256 * 1024 + 1)
    finally:
        stream.close()
    if len(body) > 256 * 1024:
        raise ValueError("Tor verification response is too large.")
    if b"chunked" not in headers.get(b"transfer-encoding", b""):
        return body
    decoded = bytearray()
    cursor = 0
    while cursor < len(body):
        end = body.find(b"\r\n", cursor)
        if end < 0:
            raise ValueError("Invalid chunked Tor verification response.")
        try:
            size = int(body[cursor:end].split(b";", 1)[0], 16)
        except ValueError as error:
            raise ValueError("Invalid chunked Tor verification response.") from error
        cursor = end + 2
        if size == 0:
            break
        decoded.extend(body[cursor:cursor + size])
        cursor += size + 2
    return bytes(decoded)


def configure_tor_webengine(port: int) -> None:
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("Invalid local SOCKS port.")
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = (
        f"--proxy-server=socks5://127.0.0.1:{port} "
        "--proxy-bypass-list=<-loopback> "
        '--host-resolver-rules="MAP * ~NOTFOUND, EXCLUDE 127.0.0.1" '
        "--disable-quic --disable-webrtc --disable-background-networking "
        "--disable-component-update --disable-sync"
    )


def tor_address_url(value: str) -> QUrl:
    text = value.strip()
    if not text:
        return QUrl("https://duckduckgo.com/")
    if any(character.isspace() for character in text):
        return QUrl("https://duckduckgo.com/?q=" + quote_plus(text))
    explicit_scheme = re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", text)
    if explicit_scheme and explicit_scheme.group(0)[:-1].casefold() not in {"http", "https"}:
        raise ValueError("Only HTTP and HTTPS web addresses are supported.")
    if "://" not in text:
        if "." not in text:
            return QUrl("https://duckduckgo.com/?q=" + quote_plus(text))
        text = "https://" + text
    url = QUrl(text)
    host = url.host().casefold()
    if (
        not url.isValid()
        or url.scheme().casefold() not in {"http", "https"}
        or url.userInfo()
        or not host
    ):
        raise ValueError("Enter an HTTP or HTTPS website address.")
    if host.endswith(".onion"):
        label = host[:-len(".onion")]
        if len(label) != 56 or any(char not in "abcdefghijklmnopqrstuvwxyz234567" for char in label):
            raise ValueError("Enter a valid Tor v3 onion hostname.")
    return url


class TorVerificationWorker(QThread):
    verified = Signal(bool, str)

    def __init__(self, port: int):
        super().__init__()
        self.port = port

    def run(self) -> None:
        success, message = verify_tor_socks(self.port)
        self.verified.emit(success, message)


class TorBrowserLauncher(QWidget):
    def __init__(self, _desktop):
        super().__init__()
        layout = QVBoxLayout(self)
        heading = QLabel("HUMANITYOS Tor Browser")
        heading.setStyleSheet("font-size:19pt;font-weight:650;")
        layout.addWidget(heading)
        explanation = QLabel(
            "Opens a separate, isolated HUMANITYOS browser process forced through a local "
            "Tor SOCKS5 service. Browsing stays disabled unless the service passes Tor's "
            "connection check. This QtWebEngine app is not the official Tor Browser and "
            "does not provide all of its fingerprinting protections."
        )
        explanation.setWordWrap(True)
        layout.addWidget(explanation)
        row = QHBoxLayout()
        row.addWidget(QLabel("Local Tor SOCKS port"))
        self.port = QComboBox()
        self.port.addItems([str(port) for port in SUPPORTED_TOR_PORTS])
        row.addWidget(self.port)
        row.addStretch(1)
        layout.addLayout(row)
        self.status = QLabel("Uses an existing local Tor service; HUMANITYOS does not start Tor.")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.launch_button = QPushButton("Open Tor Browser")
        self.launch_button.setObjectName("accentButton")
        self.launch_button.clicked.connect(self.launch_browser)
        layout.addWidget(self.launch_button)
        layout.addStretch(1)

    def launch_browser(self) -> None:
        port = int(self.port.currentText())
        if not is_loopback_socks_available(port):
            self.status.setText(
                f"No local service is listening on 127.0.0.1:{port}. "
                "Start Tor locally, then try again."
            )
            QMessageBox.warning(self, "Tor service unavailable", self.status.text())
            return
        project_main = Path(__file__).resolve().parents[2] / "main.py"
        if not project_main.is_file():
            QMessageBox.critical(
                self, "Cannot start Tor Browser", f"HUMANITYOS entry point not found: {project_main}"
            )
            return
        started, _process_id = QProcess.startDetached(
            sys.executable,
            [str(project_main), "--tor-browser", "--tor-socks-port", str(port)],
            str(project_main.parent),
        )
        if not started:
            QMessageBox.critical(self, "Cannot start Tor Browser", "The browser process could not start.")
            return
        self.status.setText(
            f"Started an isolated HUMANITYOS Tor Browser process using port {port}. "
            "It will verify Tor before enabling browsing."
        )


class TorWebPage:
    def acceptNavigationRequest(self, url, navigation_type, is_main_frame) -> bool:
        return url.scheme().casefold() in {"http", "https"}


def create_tor_browser_window(port: int) -> QWidget:
    from PySide6.QtWebEngineCore import (
        QWebEngineDownloadRequest,
        QWebEnginePage,
        QWebEngineProfile,
        QWebEngineUrlRequestInterceptor,
    )
    from PySide6.QtWebEngineWidgets import QWebEngineView

    class RequestGuard(QWebEngineUrlRequestInterceptor):
        def interceptRequest(self, info) -> None:
            scheme = info.requestUrl().scheme().casefold()
            if scheme not in {"http", "https", "ws", "wss"}:
                info.block(True)

    class Page(QWebEnginePage):
        def acceptNavigationRequest(self, url, navigation_type, is_main_frame) -> bool:
            return TorWebPage().acceptNavigationRequest(url, navigation_type, is_main_frame)

    from PySide6.QtWidgets import QMainWindow, QStatusBar

    class Window(QMainWindow):
        def __init__(self):
            super().__init__()
            self.setWindowTitle("HUMANITYOS Tor Browser")
            self.resize(1180, 760)
            root = QWidget()
            layout = QVBoxLayout(root)
            navigation = QHBoxLayout()
            self.back = QPushButton("Back")
            self.forward = QPushButton("Forward")
            self.reload = QPushButton("Reload")
            self.address = QLineEdit()
            self.address.setPlaceholderText("Search or enter an .onion, HTTP, or HTTPS address")
            self.go = QPushButton("Go")
            self.back.clicked.connect(lambda: self.view.back())
            self.forward.clicked.connect(lambda: self.view.forward())
            self.reload.clicked.connect(lambda: self.view.reload())
            self.go.clicked.connect(self.navigate)
            self.address.returnPressed.connect(self.navigate)
            for item in (self.back, self.forward, self.reload, self.address, self.go):
                navigation.addWidget(item)
            navigation.setStretch(3, 1)
            layout.addLayout(navigation)
            self.banner = QLabel(
                "Checking that the local SOCKS5 service exits through Tor. No site is loaded yet."
            )
            self.banner.setWordWrap(True)
            layout.addWidget(self.banner)
            self.view = QWebEngineView()
            self.view.setEnabled(False)
            self.profile = QWebEngineProfile(self)
            self.profile.setHttpCacheType(QWebEngineProfile.HttpCacheType.MemoryHttpCache)
            self.profile.setPersistentCookiesPolicy(
                QWebEngineProfile.PersistentCookiesPolicy.NoPersistentCookies
            )
            self.guard = RequestGuard(self.profile)
            self.profile.setUrlRequestInterceptor(self.guard)
            self.page = Page(self.profile, self.view)
            self.view.setPage(self.page)
            self.view.urlChanged.connect(self.update_address)
            self.view.loadFinished.connect(self.page_loaded)
            self.profile.downloadRequested.connect(self.download_requested)
            layout.addWidget(self.view, 1)
            self.setCentralWidget(root)
            status = QStatusBar()
            self.setStatusBar(status)
            self.statusBar().showMessage(f"Tor SOCKS · 127.0.0.1:{port} · ephemeral browser data")
            self.worker = TorVerificationWorker(port)
            self.worker.verified.connect(self.verification_finished)
            self.worker.start()
            self.tor_verified = False

        def verification_finished(self, success: bool, message: str) -> None:
            self.banner.setText(message)
            if not success:
                self.address.setEnabled(False)
                self.go.setEnabled(False)
                self.statusBar().showMessage(
                    "Browsing disabled · Tor was not verified · no direct connection fallback"
                )
                return
            self.tor_verified = True
            self.address.setEnabled(True)
            self.go.setEnabled(True)
            self.view.setEnabled(True)
            self.banner.setText(
                "Tor connection verified. This browser uses an ephemeral profile; "
                "it is not a substitute for official Tor Browser protections."
            )
            self.view.setUrl(QUrl("https://duckduckgo.com/"))

        def navigate(self) -> None:
            if not self.tor_verified:
                return
            try:
                url = tor_address_url(self.address.text())
            except ValueError as error:
                QMessageBox.warning(self, "Tor Browser", str(error))
                return
            self.view.setUrl(url)

        def update_address(self, url: QUrl) -> None:
            self.address.setText(url.toString())

        def page_loaded(self, success: bool) -> None:
            if not success:
                self.statusBar().showMessage(
                    "Page unavailable through Tor · check the local Tor service and try again"
                )

        def download_requested(self, download: QWebEngineDownloadRequest) -> None:
            from PySide6.QtWidgets import QFileDialog

            filename, _ = QFileDialog.getSaveFileName(
                self, "Save download", download.downloadFileName(), "All files (*)"
            )
            if not filename:
                download.cancel()
                return
            target = Path(filename)
            download.setDownloadDirectory(str(target.parent))
            download.setDownloadFileName(target.name)
            download.accept()

        def closeEvent(self, event) -> None:
            if self.worker.isRunning():
                self.worker.wait(11_000)
            super().closeEvent(event)

    return Window()
