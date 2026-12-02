from __future__ import annotations

import shutil
import zipfile
from pathlib import Path

from PySide6.QtCore import QPoint, QRect, Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QGuiApplication, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QColorDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)


class AnnotationPreview(QWidget):
    def __init__(self):
        super().__init__()
        self.image = QPixmap()
        self.color = QColor("#ef5350")
        self.last_point: QPoint | None = None
        self.undo_stack: list[QPixmap] = []
        self.setMinimumHeight(190)
        self.setMouseTracking(True)

    def set_image(self, image: QPixmap) -> None:
        self.image = image.copy()
        self.undo_stack.clear()
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#171b22"))
        if self.image.isNull():
            painter.setPen(QColor("#a3a8b2"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Capture a preview to annotate")
            return
        target = self._target_rect()
        painter.drawPixmap(target, self.image)

    def _target_rect(self) -> QRect:
        if self.image.isNull():
            return QRect()
        scaled = self.image.size()
        scaled.scale(self.size(), Qt.AspectRatioMode.KeepAspectRatio)
        return QRect(
            (self.width() - scaled.width()) // 2,
            (self.height() - scaled.height()) // 2,
            scaled.width(),
            scaled.height(),
        )

    def _image_point(self, point: QPoint) -> QPoint | None:
        target = self._target_rect()
        if not target.contains(point):
            return None
        return QPoint(
            (point.x() - target.x()) * self.image.width() // max(target.width(), 1),
            (point.y() - target.y()) * self.image.height() // max(target.height(), 1),
        )

    def mousePressEvent(self, event) -> None:
        point = self._image_point(event.position().toPoint())
        if event.button() == Qt.MouseButton.LeftButton and point is not None:
            self.undo_stack.append(self.image.copy())
            self.undo_stack = self.undo_stack[-10:]
            self.last_point = point

    def mouseMoveEvent(self, event) -> None:
        point = self._image_point(event.position().toPoint())
        if self.last_point is None or point is None or not event.buttons() & Qt.MouseButton.LeftButton:
            return
        painter = QPainter(self.image)
        painter.setPen(
            QPen(self.color, max(2, self.image.width() // 500), Qt.PenStyle.SolidLine,
                 Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        )
        painter.drawLine(self.last_point, point)
        painter.end()
        self.last_point = point
        self.update()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.last_point = None

    def undo(self) -> None:
        if self.undo_stack:
            self.image = self.undo_stack.pop()
            self.update()


class ScreenshotApp(QWidget):
    def __init__(self, desktop):
        super().__init__()
        self.desktop = desktop
        layout = QVBoxLayout(self)
        heading = QLabel("Capture your desktop")
        heading.setStyleSheet("font-size: 19pt; font-weight: 650;")
        layout.addWidget(heading)
        note = QLabel("A screenshot includes everything visible on your primary display.")
        note.setStyleSheet("color: #8fa9bd;")
        layout.addWidget(note)
        self.preview = AnnotationPreview()
        layout.addWidget(self.preview, 1)
        actions = QHBoxLayout()
        capture = QPushButton("Capture preview")
        brush = QPushButton("Brush color")
        undo = QPushButton("Undo")
        save = QPushButton("Save screenshot")
        save.setObjectName("accentButton")
        capture.clicked.connect(self.capture)
        brush.clicked.connect(self.choose_color)
        undo.clicked.connect(self.preview.undo)
        save.clicked.connect(self.save)
        actions.addStretch(1)
        actions.addWidget(capture)
        actions.addWidget(brush)
        actions.addWidget(undo)
        actions.addWidget(save)
        layout.addLayout(actions)
        self.image = QPixmap()

    def capture(self) -> None:
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            QMessageBox.warning(self, "Screenshot", "No display is available.")
            return
        image = screen.grabWindow(0)
        if image.isNull():
            QMessageBox.warning(self, "Screenshot", "The display capture failed.")
            return
        self.image = image
        self.preview.set_image(image)

    def choose_color(self) -> None:
        color = QColorDialog.getColor(self.preview.color, self, "Annotation color")
        if color.isValid():
            self.preview.color = color

    def save(self) -> None:
        if self.image.isNull():
            self.capture()
        if self.preview.image.isNull():
            return
        filename, _ = QFileDialog.getSaveFileName(
            self, "Save screenshot", str(Path.home() / "Pictures" / "HUMANITYOS.png"), "PNG image (*.png)"
        )
        if not filename:
            return
        if not self.preview.image.save(filename, "PNG"):
            QMessageBox.critical(self, "Screenshot", "The image could not be saved.")
            return
        self.desktop.notify("Screenshot saved", filename)


class ImageViewerApp(QWidget):
    def __init__(self, _desktop):
        super().__init__()
        self.path: Path | None = None
        self.pixmap = QPixmap()
        layout = QVBoxLayout(self)
        toolbar = QHBoxLayout()
        self.label = QLabel("No image selected")
        open_button = QPushButton("Open image")
        previous = QPushButton("Previous")
        next_button = QPushButton("Next")
        open_button.clicked.connect(self.open_image)
        previous.clicked.connect(lambda: self.step(-1))
        next_button.clicked.connect(lambda: self.step(1))
        toolbar.addWidget(open_button)
        toolbar.addWidget(previous)
        toolbar.addWidget(next_button)
        toolbar.addWidget(self.label, 1)
        layout.addLayout(toolbar)
        self.preview = QLabel("Choose an image to view")
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.preview, 1)

    def open_image(self) -> None:
        filename, _ = QFileDialog.getOpenFileName(
            self, "Open image", str(Path.home()), "Images (*.png *.jpg *.jpeg *.bmp *.gif *.webp)"
        )
        if filename:
            self.show_image(Path(filename))

    def show_image(self, path: Path) -> None:
        pixmap = QPixmap(str(path))
        if pixmap.isNull():
            QMessageBox.warning(self, "Image Viewer", "This image could not be opened.")
            return
        self.path, self.pixmap = path, pixmap
        self.label.setText(f"{path.name} · {pixmap.width()} × {pixmap.height()}")
        self._scale()

    def _scale(self) -> None:
        if not self.pixmap.isNull():
            self.preview.setPixmap(
                self.pixmap.scaled(
                    self.preview.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )

    def resizeEvent(self, event) -> None:
        self._scale()
        super().resizeEvent(event)

    def step(self, direction: int) -> None:
        if self.path is None:
            self.open_image()
            return
        extensions = {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp"}
        candidates = sorted(
            (path for path in self.path.parent.iterdir() if path.suffix.casefold() in extensions),
            key=lambda path: path.name.casefold(),
        )
        if not candidates:
            return
        index = candidates.index(self.path)
        self.show_image(candidates[(index + direction) % len(candidates)])


class ArchiveApp(QWidget):
    def __init__(self, _desktop):
        super().__init__()
        layout = QVBoxLayout(self)
        title = QLabel("Archive Manager")
        title.setStyleSheet("font-size: 19pt; font-weight: 650;")
        layout.addWidget(title)
        desc = QLabel("Create ZIP archives or extract an archive into a folder you choose.")
        desc.setStyleSheet("color: #8fa9bd;")
        layout.addWidget(desc)
        create = QPushButton("Create ZIP archive")
        extract = QPushButton("Extract ZIP archive")
        create.setObjectName("accentButton")
        create.clicked.connect(self.create_archive)
        extract.clicked.connect(self.extract_archive)
        layout.addWidget(create)
        layout.addWidget(extract)
        layout.addStretch(1)

    def create_archive(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(self, "Choose files to archive", str(Path.home()))
        if not files:
            return
        target, _ = QFileDialog.getSaveFileName(
            self, "Create ZIP archive", str(Path(files[0]).with_suffix(".zip")), "ZIP files (*.zip)"
        )
        if not target:
            return
        try:
            with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
                for filename in files:
                    archive.write(filename, Path(filename).name)
        except (OSError, zipfile.BadZipFile) as error:
            QMessageBox.critical(self, "Archive Manager", str(error))
            return
        QMessageBox.information(self, "Archive Manager", f"Created {target}")

    def extract_archive(self) -> None:
        filename, _ = QFileDialog.getOpenFileName(
            self, "Choose a ZIP archive", str(Path.home()), "ZIP files (*.zip)"
        )
        if not filename:
            return
        destination = QFileDialog.getExistingDirectory(self, "Choose extraction folder", str(Path.home()))
        if not destination:
            return
        answer = QMessageBox.question(
            self,
            "Extract archive",
            f"Extract all files from {Path(filename).name} into {destination}?",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        root = Path(destination).resolve()
        try:
            with zipfile.ZipFile(filename) as archive:
                members = archive.infolist()
                if len(members) > 10_000 or sum(member.file_size for member in members) > 2 * 1024**3:
                    raise ValueError("This archive exceeds HUMANITYOS extraction safety limits.")
                for member in members:
                    target = (root / member.filename).resolve()
                    try:
                        target.relative_to(root)
                    except ValueError as error:
                        raise ValueError("The archive contains a path outside the selected folder.") from error
                archive.extractall(root)
        except (OSError, ValueError, zipfile.BadZipFile, RuntimeError) as error:
            QMessageBox.critical(self, "Cannot extract archive", str(error))
            return
        QMessageBox.information(self, "Archive Manager", "Archive extracted successfully.")


class AppStoreApp(QWidget):
    def __init__(self, desktop):
        super().__init__()
        self.desktop = desktop
        layout = QVBoxLayout(self)
        heading = QLabel("HUMANITY Store")
        heading.setStyleSheet("font-size: 20pt; font-weight: 650;")
        layout.addWidget(heading)
        note = QLabel(
            "Built-in HUMANITYOS applications can be enabled or hidden per profile. "
            "No third-party packages are downloaded or silently installed."
        )
        note.setWordWrap(True)
        note.setStyleSheet("color: #8fa9bd;")
        layout.addWidget(note)
        self.list_layout = QVBoxLayout()
        layout.addLayout(self.list_layout)
        layout.addStretch(1)
        self.refresh()

    def refresh(self) -> None:
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for app_id, name, description in self.desktop.store_catalog:
            row = QHBoxLayout()
            text = QLabel(f"<b>{name}</b><br><span style='color:#8fa9bd'>{description}</span>")
            enabled = self.desktop.is_app_enabled(app_id)
            action = QPushButton("Installed · Remove" if enabled else "Install")
            action.clicked.connect(
                lambda _checked=False, target=app_id, state=not enabled: self.set_enabled(target, state)
            )
            row.addWidget(text, 1)
            row.addWidget(action)
            wrapper = QWidget()
            wrapper.setLayout(row)
            self.list_layout.addWidget(wrapper)

    def set_enabled(self, app_id: str, enabled: bool) -> None:
        answer = QMessageBox.question(
            self,
            "Change app availability",
            f"{'Enable' if enabled else 'Remove'} {self.desktop.app_title(app_id)} for this profile?",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.desktop.set_app_enabled(app_id, enabled)
        self.refresh()


class MediaPlayerApp(QWidget):
    def __init__(self, _desktop):
        super().__init__()
        from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
        from PySide6.QtMultimediaWidgets import QVideoWidget

        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.player.setAudioOutput(self.audio)
        self.video = QVideoWidget()
        self.player.setVideoOutput(self.video)
        layout = QVBoxLayout(self)
        layout.addWidget(self.video, 1)
        actions = QHBoxLayout()
        open_button = QPushButton("Open media")
        play = QPushButton("Play / pause")
        stop = QPushButton("Stop")
        open_button.clicked.connect(self.open_media)
        play.clicked.connect(self.toggle_play)
        stop.clicked.connect(self.player.stop)
        actions.addWidget(open_button)
        actions.addWidget(play)
        actions.addWidget(stop)
        layout.addLayout(actions)

    def open_media(self) -> None:
        filename, _ = QFileDialog.getOpenFileName(self, "Open media", str(Path.home()))
        if filename:
            self.player.setSource(QUrl.fromLocalFile(filename))
            self.player.play()

    def toggle_play(self) -> None:
        from PySide6.QtMultimedia import QMediaPlayer

        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            self.player.play()
