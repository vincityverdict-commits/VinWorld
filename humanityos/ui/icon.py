from __future__ import annotations


from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget




class LineIcon(QWidget):
   def __init__(self, name: str, color: str, parent: QWidget | None = None):
       super().__init__(parent)
       self.name = name
       self.color = QColor(color)
       self.setFixedSize(26, 26)


   def set_color(self, color: str) -> None:
       self.color = QColor(color)
       self.update()


   def paintEvent(self, _event) -> None:
       painter = QPainter(self)
       painter.setRenderHint(QPainter.RenderHint.Antialiasing)
       painter.scale(self.width() / 24, self.height() / 24)
       painter.setPen(QPen(self.color, 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
       painter.setBrush(Qt.BrushStyle.NoBrush)
       p = QPainterPath()
       name = self.name
       if name == "start":
           painter.setBrush(self.color)
           for x, y in ((2, 2), (13, 2), (2, 13), (13, 13)):
               painter.drawRoundedRect(x, y, 8, 8, 1, 1)
           return
       if name == "files":
           p.moveTo(2, 7)
           p.lineTo(9, 7)
           p.lineTo(11, 9)
           p.lineTo(22, 9)
           p.lineTo(21, 20)
           p.lineTo(3, 20)
           p.closeSubpath()
           painter.drawPath(p)
       elif name == "browser":
           painter.drawEllipse(3, 3, 18, 18)
           painter.drawLine(3, 12, 21, 12)
           painter.drawEllipse(8, 3, 8, 18)
       elif name in {"notes", "editor"}:
           p.moveTo(6, 2)
           p.lineTo(15, 2)
           p.lineTo(19, 6)
           p.lineTo(19, 22)
           p.lineTo(5, 22)
           p.lineTo(5, 2)
           p.moveTo(15, 2)
           p.lineTo(15, 7)
           p.lineTo(19, 7)
           painter.drawPath(p)
           for y in (11, 15, 19):
               painter.drawLine(8, y, 16, y)
       elif name == "terminal":
           painter.drawRoundedRect(2, 4, 20, 16, 3, 3)
           painter.drawLine(6, 9, 9, 12)
           painter.drawLine(9, 12, 6, 15)
           painter.drawLine(12, 15, 17, 15)
       elif name == "taskmanager":
           painter.drawRoundedRect(3, 3, 18, 18, 3, 3)
           painter.drawLine(6, 16, 9, 12)
           painter.drawLine(9, 12, 12, 14)
           painter.drawLine(12, 14, 17, 8)
       elif name == "settings":
           painter.drawEllipse(8, 8, 8, 8)
           painter.drawEllipse(10, 10, 4, 4)
           for angle in range(0, 360, 45):
               painter.save()
               painter.translate(12, 12)
               painter.rotate(angle)
               painter.drawLine(0, -8, 0, -11)
               painter.restore()
       elif name == "calendar":
           painter.drawRoundedRect(3, 5, 18, 16, 2, 2)
           painter.drawLine(3, 10, 21, 10)
           painter.drawLine(8, 3, 8, 7)
           painter.drawLine(16, 3, 16, 7)
           painter.drawPoint(8, 14)
           painter.drawPoint(12, 14)
           painter.drawPoint(16, 14)
           painter.drawPoint(8, 18)
           painter.drawPoint(12, 18)
       elif name == "calculator":
           painter.drawRoundedRect(5, 2, 14, 20, 2, 2)
           painter.drawRect(8, 5, 8, 4)
           for x, y in ((8, 12), (12, 12), (16, 12), (8, 16), (12, 16), (16, 16)):
               painter.drawPoint(x, y)
       elif name == "image":
           painter.drawRoundedRect(2, 4, 20, 16, 2, 2)
           painter.drawEllipse(6, 7, 3, 3)
           p.moveTo(4, 18)
           p.lineTo(10, 12)
           p.lineTo(14, 16)
           p.lineTo(17, 13)
           p.lineTo(21, 18)
           painter.drawPath(p)
       elif name == "power":
           painter.drawArc(4, 4, 16, 16, 135 * 16, 270 * 16)
           painter.drawLine(12, 2, 12, 12)
       elif name == "games":
           painter.drawRoundedRect(3, 6, 18, 12, 4, 4)
           painter.drawLine(7, 12, 11, 12)
           painter.drawLine(9, 10, 9, 14)
           painter.drawPoint(16, 10)
           painter.drawPoint(18, 13)
       else:
           painter.drawRoundedRect(4, 4, 16, 16, 4, 4)
       painter.end()
