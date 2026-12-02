from __future__ import annotations

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import QColorDialog, QFileDialog, QLabel, QMessageBox, QPushButton, QHBoxLayout, QVBoxLayout, QWidget


class PaintCanvas(QWidget):
    def __init__(self):
        super().__init__()
        self.image = QImage(1200, 800, QImage.Format.Format_ARGB32_Premultiplied)
        self.image.fill(Qt.GlobalColor.white)
        self.color = QColor("#15243a")
        self.last_point: QPoint | None = None
        self.setMinimumSize(500, 330)
        self.setCursor(Qt.CursorShape.CrossCursor)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), Qt.GlobalColor.white)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawImage(self.rect(), self.image)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.last_point = self._image_point(event.position().toPoint())

    def mouseMoveEvent(self, event) -> None:
        if self.last_point is None or not event.buttons() & Qt.MouseButton.LeftButton:
            return
        current = self._image_point(event.position().toPoint())
        painter = QPainter(self.image)
        painter.setPen(QPen(self.color, 8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.drawLine(self.last_point, current)
        painter.end()
        self.last_point = current
        self.update()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.last_point = None

    def _image_point(self, point: QPoint) -> QPoint:
        return QPoint(
            max(0, min(self.image.width() - 1, point.x() * self.image.width() // max(self.width(), 1))),
            max(0, min(self.image.height() - 1, point.y() * self.image.height() // max(self.height(), 1))),
        )

    def clear(self) -> None:
        self.image.fill(Qt.GlobalColor.white)
        self.update()


class PaintApp(QWidget):
    def __init__(self, _desktop):
        super().__init__()
        layout = QVBoxLayout(self)
        toolbar = QHBoxLayout()
        color = QPushButton("Brush color")
        clear = QPushButton("Clear canvas")
        save = QPushButton("Save image")
        save.setObjectName("accentButton")
        self.canvas = PaintCanvas()
        color.clicked.connect(self.choose_color)
        clear.clicked.connect(self.canvas.clear)
        save.clicked.connect(self.save_image)
        toolbar.addWidget(QLabel("Paint Studio"))
        toolbar.addStretch(1)
        toolbar.addWidget(color)
        toolbar.addWidget(clear)
        toolbar.addWidget(save)
        layout.addLayout(toolbar)
        layout.addWidget(self.canvas, 1)

    def choose_color(self) -> None:
        color = QColorDialog.getColor(self.canvas.color, self, "Choose brush color")
        if color.isValid():
            self.canvas.color = color

    def save_image(self) -> None:
        filename, _ = QFileDialog.getSaveFileName(
            self, "Save painting", "HUMANITYOS-Painting.png", "PNG image (*.png)"
        )
        if not filename:
            return
        if not self.canvas.image.save(filename, "PNG"):
            QMessageBox.critical(self, "Paint Studio", "The image could not be saved.")
            return
        QMessageBox.information(self, "Paint Studio", f"Saved painting to {filename}.")
