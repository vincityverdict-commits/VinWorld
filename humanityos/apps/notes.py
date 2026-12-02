from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QMessageBox,
    QVBoxLayout,
    QWidget,
)


class NotesApp(QWidget):
    def __init__(self, _desktop):
        super().__init__()
        self.current_path: Path | None = None
        layout = QVBoxLayout(self)
        toolbar = QHBoxLayout()
        self.location = QLabel("Untitled document")
        self.location.setStyleSheet("color: #8fa9bd;")
        toolbar.addWidget(self.location)
        toolbar.addStretch()
        new_button = QPushButton("New")
        open_button = QPushButton("Open")
        save_button = QPushButton("Save")
        save_button.setObjectName("accentButton")
        new_button.clicked.connect(self.new_document)
        open_button.clicked.connect(self.open_document)
        save_button.clicked.connect(self.save_document)
        toolbar.addWidget(new_button)
        toolbar.addWidget(open_button)
        toolbar.addWidget(save_button)
        layout.addLayout(toolbar)
        self.editor = QPlainTextEdit()
        self.editor.setPlaceholderText("Start writing…")
        self.editor.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        layout.addWidget(self.editor, 1)

    def new_document(self) -> None:
        if self.editor.document().isModified():
            answer = QMessageBox.question(
                self,
                "Unsaved changes",
                "Save your changes before creating a new document?",
                QMessageBox.StandardButton.Save
                | QMessageBox.StandardButton.Discard
                | QMessageBox.StandardButton.Cancel,
            )
            if answer == QMessageBox.StandardButton.Cancel:
                return
            if answer == QMessageBox.StandardButton.Save and not self.save_document():
                return
        self.editor.clear()
        self.current_path = None
        self.location.setText("Untitled document")
        self.editor.document().setModified(False)

    def open_document(self) -> None:
        filename, _ = QFileDialog.getOpenFileName(
            self, "Open text document", str(Path.home()), "Text files (*.txt *.md *.py *.log);;All files (*)"
        )
        if not filename:
            return
        try:
            content = Path(filename).read_text(encoding="utf-8")
        except (OSError, UnicodeError) as error:
            QMessageBox.critical(self, "Cannot open document", str(error))
            return
        self.current_path = Path(filename)
        self.location.setText(str(self.current_path))
        self.editor.setPlainText(content)
        self.editor.document().setModified(False)

    def save_document(self) -> bool:
        if self.current_path is None:
            filename, _ = QFileDialog.getSaveFileName(
                self, "Save text document", str(Path.home() / "Untitled.txt"), "Text files (*.txt)"
            )
            if not filename:
                return False
            self.current_path = Path(filename)
        try:
            self.current_path.write_text(self.editor.toPlainText(), encoding="utf-8")
        except OSError as error:
            QMessageBox.critical(self, "Cannot save document", str(error))
            return False
        self.location.setText(str(self.current_path))
        self.editor.document().setModified(False)
        return True

    def closeEvent(self, event) -> None:
        if not self.editor.document().isModified():
            event.accept()
            return
        answer = QMessageBox.question(
            self,
            "Unsaved changes",
            "Save changes to this document before closing?",
            QMessageBox.StandardButton.Save
            | QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Save,
        )
        if answer == QMessageBox.StandardButton.Save and self.save_document():
            event.accept()
        elif answer == QMessageBox.StandardButton.Discard:
            event.accept()
        else:
            event.ignore()
