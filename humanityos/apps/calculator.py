from __future__ import annotations

import ast
import operator

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QLineEdit, QMessageBox, QPushButton, QVBoxLayout, QWidget


_BINARY_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY_OPERATORS = {ast.UAdd: operator.pos, ast.USub: operator.neg}


def calculate(expression: str) -> float | int:
    if not expression.strip() or len(expression) > 160:
        raise ValueError("Enter an expression under 160 characters.")
    tree = ast.parse(expression, mode="eval")

    def evaluate(node: ast.AST, depth: int = 0) -> float | int:
        if depth > 24:
            raise ValueError("Expression is too complex.")
        if isinstance(node, ast.Expression):
            return evaluate(node.body, depth + 1)
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _BINARY_OPERATORS:
            left = evaluate(node.left, depth + 1)
            right = evaluate(node.right, depth + 1)
            if isinstance(node.op, ast.Pow) and abs(right) > 100:
                raise ValueError("Exponent is too large.")
            result = _BINARY_OPERATORS[type(node.op)](left, right)
            if type(result) not in (int, float):
                raise ValueError("The result must be a real number.")
            if abs(result) > 1e100:
                raise ValueError("Result is too large.")
            return result
        if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPERATORS:
            return _UNARY_OPERATORS[type(node.op)](evaluate(node.operand, depth + 1))
        raise ValueError("Only basic arithmetic and parentheses are supported.")

    return evaluate(tree)


class CalculatorApp(QWidget):
    def __init__(self, _desktop):
        super().__init__()
        layout = QVBoxLayout(self)
        self.display = QLineEdit()
        self.display.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.display.setMinimumHeight(56)
        self.display.setPlaceholderText("0")
        self.display.returnPressed.connect(self.evaluate)
        layout.addWidget(self.display)
        grid = QGridLayout()
        keys = (
            ("C", "(", ")", "÷"),
            ("7", "8", "9", "×"),
            ("4", "5", "6", "−"),
            ("1", "2", "3", "+"),
            ("±", "0", ".", "="),
        )
        for row, values in enumerate(keys):
            for column, value in enumerate(values):
                button = QPushButton(value)
                button.setMinimumSize(56, 48)
                button.clicked.connect(lambda _checked=False, key=value: self.press(key))
                grid.addWidget(button, row, column)
        layout.addLayout(grid)

    def press(self, key: str) -> None:
        if key == "C":
            self.display.clear()
        elif key == "=":
            self.evaluate()
        elif key == "±":
            value = self.display.text()
            if value.startswith("-"):
                self.display.setText(value[1:])
            elif value:
                self.display.setText("-" + value)
        else:
            replacements = {"÷": "/", "×": "*", "−": "-"}
            self.display.insert(replacements.get(key, key))

    def evaluate(self) -> None:
        try:
            result = calculate(self.display.text())
        except (ValueError, SyntaxError, ZeroDivisionError, OverflowError) as error:
            QMessageBox.warning(self, "Calculator", str(error))
            return
        self.display.setText(str(result))
