from __future__ import annotations


import platform


import psutil
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
   QApplication,
   QDialog,
   QFormLayout,
   QFrame,
   QHBoxLayout,
   QLabel,
   QProgressBar,
   QPushButton,
   QStackedWidget,
   QVBoxLayout,
)


from humanityos.ui.theme import register_system_fonts, stylesheet




class BootScreen(QDialog):
   """A simulated firmware-inspired startup screen; it does not replace PC BIOS/UEFI."""


   def __init__(self):
       super().__init__(None, Qt.WindowType.SplashScreen | Qt.WindowType.FramelessWindowHint)
       register_system_fonts()
       self.setFixedSize(760, 500)
       self.setStyleSheet(stylesheet("dark"))
       self.messages = (
           "Initializing HUMANITYOS startup...",
           "Checking local profile services...",
           "Preparing your workspace...",
           "Startup checks complete.",
       )
       root = QVBoxLayout(self)
       root.setContentsMargins(0, 0, 0, 0)
       self.pages = QStackedWidget()
       root.addWidget(self.pages)
       self._build_startup_page()
       self._build_setup_page()
       self.step = 0
       self.timer = QTimer(self)
       self.timer.timeout.connect(self.advance)


   def _build_startup_page(self) -> None:
       page = QFrame()
       page.setObjectName("firmwarePage")
       layout = QVBoxLayout(page)
       layout.setContentsMargins(42, 30, 42, 28)
       layout.setSpacing(18)
       top = QHBoxLayout()
       brand = QLabel("H")
       brand.setObjectName("firmwareLogo")
       brand.setAlignment(Qt.AlignmentFlag.AlignCenter)
       brand.setFixedSize(42, 42)
       top.addWidget(brand)
       identity = QVBoxLayout()
       name = QLabel("HUMANITYOS")
       name.setStyleSheet("font-size:15pt;font-weight:650;")
       descriptor = QLabel("STARTUP")
       descriptor.setObjectName("secondaryText")
       descriptor.setStyleSheet("font-size:8pt;")
       identity.addWidget(name)
       identity.addWidget(descriptor)
       top.addLayout(identity)
       top.addStretch(1)
       self.version_label = QLabel("VERSION 1.0")
       self.version_label.setObjectName("secondaryText")
       top.addWidget(self.version_label, 0, Qt.AlignmentFlag.AlignVCenter)
       layout.addLayout(top)
       divider = QFrame()
       divider.setFrameShape(QFrame.Shape.HLine)
       divider.setObjectName("firmwareDivider")
       layout.addWidget(divider)
       heading = QLabel("System startup")
       heading.setStyleSheet("font-size:24pt;font-weight:600;")
       layout.addWidget(heading)
       explanation = QLabel(
           "A firmware-inspired HUMANITYOS startup screen. Your PC's BIOS/UEFI "
           "and Windows continue to handle hardware and operating-system startup."
       )
       explanation.setObjectName("secondaryText")
       explanation.setWordWrap(True)
       layout.addWidget(explanation)
       facts = QFormLayout()
       facts.setVerticalSpacing(9)
       facts.addRow("Host system", QLabel(f"{platform.system()} {platform.release()}"))
       facts.addRow("Processor", QLabel(platform.processor() or platform.machine()))
       facts.addRow("Installed memory", QLabel(f"{psutil.virtual_memory().total / 1024**3:.1f} GB"))
       self.facts = facts
       layout.addLayout(facts)
       self.status = QLabel(self.messages[0])
       self.status.setObjectName("secondaryText")
       layout.addWidget(self.status)
       self.progress = QProgressBar()
       self.progress.setRange(0, 100)
       self.progress.setTextVisible(False)
       self.progress.setFixedHeight(5)
       layout.addWidget(self.progress)
       actions = QHBoxLayout()
       self.setup_button = QPushButton("Firmware setup  ·  F2")
       continue_button = QPushButton("Continue startup  ·  Esc")
       continue_button.setObjectName("accentButton")
       self.setup_button.clicked.connect(self.open_setup)
       continue_button.clicked.connect(self.accept)
       actions.addWidget(self.setup_button)
       actions.addStretch(1)
       actions.addWidget(continue_button)
       layout.addLayout(actions)
       disclaimer = QLabel("SIMULATED STARTUP · Does not access or modify PC firmware")
       disclaimer.setObjectName("secondaryText")
       disclaimer.setStyleSheet("font-size:8pt;")
       layout.addWidget(disclaimer)
       self.pages.addWidget(page)


   def _build_setup_page(self) -> None:
       page = QFrame()
       page.setObjectName("firmwarePage")
       layout = QVBoxLayout(page)
       layout.setContentsMargins(42, 34, 42, 30)
       title = QLabel("HUMANITYOS setup")
       title.setStyleSheet("font-size:24pt;font-weight:600;")
       layout.addWidget(title)
       subtitle = QLabel("Startup information · simulated firmware interface")
       subtitle.setObjectName("secondaryText")
       layout.addWidget(subtitle)
       divider = QFrame()
       divider.setFrameShape(QFrame.Shape.HLine)
       divider.setObjectName("firmwareDivider")
       layout.addWidget(divider)
       form = QFormLayout()
       form.setVerticalSpacing(14)
       form.addRow("Environment", QLabel("HUMANITYOS desktop running on Windows"))
       form.addRow("Host", QLabel(f"{platform.node()} · {platform.system()} {platform.release()}"))
       form.addRow("Processor", QLabel(platform.processor() or platform.machine()))
       form.addRow("Memory", QLabel(f"{psutil.virtual_memory().total / 1024**3:.1f} GB detected"))
       form.addRow("Boot target", QLabel("HUMANITYOS sign-in"))
       layout.addLayout(form)
       layout.addStretch(1)
       note = QLabel(
           "This is an in-app setup preview. Restart options, hardware configuration "
           "and real BIOS/UEFI settings remain controlled by your PC manufacturer and Windows."
       )
       note.setWordWrap(True)
       note.setObjectName("secondaryText")
       layout.addWidget(note)
       actions = QHBoxLayout()
       back = QPushButton("Back to startup")
       continue_button = QPushButton("Continue to sign in")
       continue_button.setObjectName("accentButton")
       back.clicked.connect(self.close_setup)
       continue_button.clicked.connect(self.accept)
       actions.addWidget(back)
       actions.addStretch(1)
       actions.addWidget(continue_button)
       layout.addLayout(actions)
       self.pages.addWidget(page)


   def start(self) -> None:
       screen = QApplication.primaryScreen()
       if screen is not None:
           self.move(screen.availableGeometry().center() - self.rect().center())
       self.show()
       self.timer.start(45)
       self.exec()


   def advance(self) -> None:
       self.step = min(100, self.step + 2)
       self.progress.setValue(self.step)
       self.status.setText(self.messages[min(3, self.step // 28)])
       if self.step >= 100:
           self.timer.stop()
           self.accept()


   def open_setup(self) -> None:
       self.timer.stop()
       self.pages.setCurrentIndex(1)


   def close_setup(self) -> None:
       self.pages.setCurrentIndex(0)
       if self.step < 100:
           self.timer.start(45)


   def keyPressEvent(self, event: QKeyEvent) -> None:
       if event.key() == Qt.Key.Key_F2:
           self.open_setup()
           return
       if event.key() == Qt.Key.Key_Escape:
           if self.pages.currentIndex() == 1:
               self.close_setup()
           else:
               self.accept()
           return
       super().keyPressEvent(event)
