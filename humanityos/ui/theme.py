from __future__ import annotations


import os
from pathlib import Path


from PySide6.QtGui import QColor, QFontDatabase


_fonts_loaded = False


PALETTES = {
   "dark": {
       "background": "#111318",
       "desktop": "#15171c",
       "surface": "#1c1f25",
       "surface_alt": "#242830",
       "surface_hover": "#303640",
       "border": "#343943",
       "text": "#f0f1f3",
       "muted": "#a3a8b2",
       "accent": "#91a9c5",
       "accent_hover": "#b2c4d9",
       "selection": "#354252",
       "danger": "#b84d58",
       "success": "#5d9d83",
   },
   "light": {
       "background": "#f3f4f6",
       "desktop": "#eceef1",
       "surface": "#ffffff",
       "surface_alt": "#f7f8fa",
       "surface_hover": "#e9edf2",
       "border": "#d9dde3",
       "text": "#20242b",
       "muted": "#69717d",
       "accent": "#526f90",
       "accent_hover": "#405d7e",
       "selection": "#dce5ef",
       "danger": "#b43849",
       "success": "#267459",
   },
}




def register_system_fonts() -> None:
   global _fonts_loaded
   if _fonts_loaded:
       return
   windows_root = Path(os.environ.get("WINDIR", r"C:\Windows"))
   candidates = (
       windows_root / "Fonts" / "segoeui.ttf",
       windows_root / "Fonts" / "arial.ttf",
   )
   for font_path in candidates:
       if font_path.is_file():
           QFontDatabase.addApplicationFont(str(font_path))
   _fonts_loaded = True




def palette_for(theme: str, accent: str | None = None) -> dict[str, str]:
   if theme not in PALETTES:
       raise ValueError(f"Unknown appearance theme: {theme}")
   palette = dict(PALETTES[theme])
   if accent:
       color = QColor(accent)
       if not color.isValid():
           raise ValueError("Accent must be a valid color.")
       palette["accent"] = color.name()
   return palette




def stylesheet(theme: str = "dark", accent: str | None = None) -> str:
   p = palette_for(theme, accent)
   return f"""
   QWidget {{
       color: {p['text']};
       font-family: "Segoe UI";
       font-size: 10pt;
   }}
   QMainWindow, QDialog {{ background: {p['background']}; }}
   QFrame#firmwarePage {{ background: {p['background']}; }}
   QLabel#firmwareLogo {{
       background: {p['accent']};
       color: {p['background']};
       border-radius: 9px;
       font-size: 20pt;
       font-weight: 700;
   }}
   QFrame#firmwareDivider {{ color: {p['border']}; }}
   QLabel#secondaryText {{ color: {p['muted']}; }}
   QProgressBar {{
       border: 0;
       background: {p['surface_alt']};
       border-radius: 2px;
   }}
   QProgressBar::chunk {{ background: {p['accent']}; border-radius: 2px; }}
   QFrame#desktopSurface, QMdiArea {{
       background-color: {p['desktop']};
       border: 0;
   }}
   QMdiSubWindow {{
       background: {p['surface']};
       border: 1px solid {p['border']};
       border-radius: 8px;
   }}
   QMdiSubWindow::title {{
       background: {p['surface_alt']};
       color: {p['text']};
       padding: 8px;
       border-bottom: 1px solid {p['border']};
   }}
   QMdiSubWindow::close-button, QMdiSubWindow::minimize-button,
   QMdiSubWindow::maximize-button {{
       background: transparent;
       border: 0;
       border-radius: 5px;
       padding: 3px;
   }}
   QMdiSubWindow::close-button:hover {{ background: {p['danger']}; }}
   QMdiSubWindow::minimize-button:hover, QMdiSubWindow::maximize-button:hover {{
       background: {p['surface_hover']};
   }}
   QFrame#card, QFrame#startPanel {{
       background: {p['surface']};
       border: 1px solid {p['border']};
       border-radius: 10px;
   }}
   QFrame#taskbar {{
       background: {p['surface']};
       border: 1px solid {p['border']};
       border-radius: 10px;
   }}
   QFrame#appTitleBar, QWidget#appTitleBar {{
       background: {p['surface']};
       border-bottom: 1px solid {p['border']};
   }}
   QPushButton#appWindowClose, QPushButton#appWindowMaximize,
   QPushButton#appWindowMinimize {{
       background: transparent;
       border: 0;
       border-radius: 6px;
       padding: 0;
       font-size: 13pt;
   }}
   QPushButton#appWindowClose:hover {{ background: {p['danger']}; }}
   QPushButton#appWindowMaximize:hover, QPushButton#appWindowMinimize:hover {{
       background: {p['surface_hover']};
   }}
   QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QSpinBox {{
       background: {p['background']};
       border: 1px solid {p['border']};
       border-radius: 6px;
       padding: 8px 10px;
       selection-background-color: {p['selection']};
   }}
   QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QComboBox:focus {{
       border: 1px solid {p['accent']};
   }}
   QPushButton, QToolButton {{
       background: {p['surface_alt']};
       border: 1px solid {p['border']};
       border-radius: 7px;
       padding: 8px 12px;
   }}
   QPushButton:hover, QToolButton:hover {{
       background: {p['surface_hover']};
       border-color: {p['accent']};
   }}
   QPushButton:pressed, QToolButton:pressed {{ background: {p['selection']}; }}
   QPushButton#accentButton, QToolButton#accentButton {{
       color: {p['background']};
       background: {p['accent']};
       border: 0;
       font-weight: 700;
   }}
   QPushButton#accentButton:hover {{ background: {p['accent_hover']}; }}
   QTreeView, QTableView, QListWidget {{
       background: {p['surface']};
       alternate-background-color: {p['surface_alt']};
       border: 1px solid {p['border']};
       border-radius: 10px;
       gridline-color: {p['border']};
   }}
   QHeaderView::section {{
       background: {p['surface_alt']};
       color: {p['muted']};
       border: 0;
       padding: 7px;
       font-weight: 600;
   }}
   QScrollBar:vertical {{ background: transparent; width: 10px; margin: 3px; }}
   QScrollBar::handle:vertical {{ background: {p['border']}; border-radius: 4px; min-height: 24px; }}
   QCalendarWidget QWidget {{ background: {p['surface']}; }}
   QTabWidget::pane {{
       background: {p['desktop']};
       border: 1px solid {p['border']};
       border-radius: 9px;
       top: -1px;
   }}
   QTabBar::tab {{
       background: {p['surface_alt']};
       color: {p['muted']};
       border: 1px solid {p['border']};
       border-bottom: 0;
       border-top-left-radius: 8px;
       border-top-right-radius: 8px;
       padding: 7px 16px;
       margin-right: 4px;
   }}
   QTabBar::tab:selected {{
       background: {p['surface']};
       color: {p['accent']};
   }}
   QMenu {{
       background: {p['surface']};
       border: 1px solid {p['border']};
       padding: 5px;
   }}
   QMenu::item {{ padding: 7px 22px; border-radius: 5px; }}
   QMenu::item:selected {{ background: {p['surface_hover']}; }}
   QToolTip {{
       color: {p['text']};
       background: {p['surface']};
       border: 1px solid {p['border']};
       padding: 5px;
   }}
   """
