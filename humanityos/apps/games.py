from __future__ import annotations

import random
from collections import deque

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


def merge_2048_line(line: list[int]) -> list[int]:
    values = [value for value in line if value]
    merged: list[int] = []
    index = 0
    while index < len(values):
        if index + 1 < len(values) and values[index] == values[index + 1]:
            merged.append(values[index] * 2)
            index += 2
        else:
            merged.append(values[index])
            index += 1
    return merged + [0] * (len(line) - len(merged))


def move_2048_board(
    board: list[list[int]], direction: str
) -> tuple[list[list[int]], bool]:
    if direction not in {"left", "right", "up", "down"}:
        raise ValueError("Choose left, right, up, or down.")
    size = len(board)
    if any(len(row) != size for row in board):
        raise ValueError("The game board must be square.")
    result = [[0] * size for _ in range(size)]
    if direction in {"left", "right"}:
        for row in range(size):
            values = board[row][:]
            if direction == "right":
                values.reverse()
            merged = merge_2048_line(values)
            if direction == "right":
                merged.reverse()
            result[row] = merged
    else:
        for column in range(size):
            values = [board[row][column] for row in range(size)]
            if direction == "down":
                values.reverse()
            merged = merge_2048_line(values)
            if direction == "down":
                merged.reverse()
            for row, value in enumerate(merged):
                result[row][column] = value
    return result, result != board


class GamePage(QWidget):
    def __init__(self, title: str, instructions: str):
        super().__init__()
        layout = QVBoxLayout(self)
        heading = QLabel(title)
        heading.setStyleSheet("font-size:19pt;font-weight:650;")
        layout.addWidget(heading)
        directions = QLabel(instructions)
        directions.setWordWrap(True)
        directions.setObjectName("secondaryText")
        layout.addWidget(directions)
        self.content = QVBoxLayout()
        layout.addLayout(self.content, 1)

    @staticmethod
    def clear(layout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                GamePage.clear(item.layout())


class SnakeGame(GamePage):
    SIZE = 18

    def __init__(self):
        super().__init__("Snake", "Use the arrow keys to eat the fruit. Avoid walls and yourself.")
        self.board = QGridLayout()
        self.board.setSpacing(2)
        self.cells: list[list[QLabel]] = []
        for row in range(self.SIZE):
            line = []
            for column in range(self.SIZE):
                cell = QLabel()
                cell.setFixedSize(21, 21)
                cell.setStyleSheet("background:#242830;border-radius:4px;")
                line.append(cell)
                self.board.addWidget(cell, row, column)
            self.cells.append(line)
        self.content.addLayout(self.board, 0)
        controls = QHBoxLayout()
        self.status = QLabel()
        restart = QPushButton("New game")
        restart.clicked.connect(self.reset)
        controls.addWidget(self.status, 1)
        controls.addWidget(restart)
        self.content.addLayout(controls)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        for line in self.cells:
            for cell in line:
                cell.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.reset()

    def reset(self) -> None:
        middle = self.SIZE // 2
        self.snake = deque([(middle, middle), (middle, middle - 1), (middle, middle - 2)])
        self.direction = (0, 1)
        self.pending_direction = self.direction
        self.score = 0
        self.game_over = False
        self.spawn_food()
        self.timer.start(145)
        self.paint_board()
        self.setFocus()

    def spawn_food(self) -> None:
        empty = [
            (row, column)
            for row in range(self.SIZE)
            for column in range(self.SIZE)
            if (row, column) not in self.snake
        ]
        self.food = random.choice(empty) if empty else None

    def keyPressEvent(self, event) -> None:
        directions = {
            Qt.Key.Key_Up: (-1, 0),
            Qt.Key.Key_Down: (1, 0),
            Qt.Key.Key_Left: (0, -1),
            Qt.Key.Key_Right: (0, 1),
        }
        candidate = directions.get(event.key())
        if candidate and candidate != (-self.direction[0], -self.direction[1]):
            self.pending_direction = candidate
            event.accept()
        else:
            super().keyPressEvent(event)

    def tick(self) -> None:
        if self.game_over:
            return
        self.direction = self.pending_direction
        head = self.snake[0]
        next_head = (head[0] + self.direction[0], head[1] + self.direction[1])
        eating = next_head == self.food
        body = list(self.snake) if eating else list(self.snake)[:-1]
        if (
            not 0 <= next_head[0] < self.SIZE
            or not 0 <= next_head[1] < self.SIZE
            or next_head in body
        ):
            self.game_over = True
            self.timer.stop()
            self.status.setText(f"Game over · score {self.score} · press New game")
            return
        self.snake.appendleft(next_head)
        if eating:
            self.score += 1
            self.spawn_food()
        else:
            self.snake.pop()
        self.paint_board()

    def paint_board(self) -> None:
        snake = set(self.snake)
        for row in range(self.SIZE):
            for column in range(self.SIZE):
                cell = self.cells[row][column]
                if (row, column) == self.food:
                    color = "#d98272"
                elif (row, column) in snake:
                    color = "#7894b4"
                else:
                    color = "#242830"
                cell.setStyleSheet(f"background:{color};border-radius:4px;")
        self.status.setText(f"Score · {self.score}")

    def closeEvent(self, event) -> None:
        self.timer.stop()
        super().closeEvent(event)


class Game2048(GamePage):
    def __init__(self):
        super().__init__(
            "2048",
            "Slide tiles with the arrow keys or buttons. Matching tiles merge; reach 2048.",
        )
        self.grid = QGridLayout()
        self.grid.setSpacing(6)
        self.tiles: list[list[QLabel]] = []
        for row in range(4):
            line = []
            for column in range(4):
                tile = QLabel()
                tile.setAlignment(Qt.AlignmentFlag.AlignCenter)
                tile.setFixedSize(76, 76)
                tile.setStyleSheet("background:#242830;border-radius:8px;font-size:18pt;font-weight:700;")
                line.append(tile)
                self.grid.addWidget(tile, row, column)
            self.tiles.append(line)
        self.content.addLayout(self.grid, 0)
        controls = QHBoxLayout()
        for direction, label in (("left", "←"), ("up", "↑"), ("down", "↓"), ("right", "→")):
            button = QPushButton(label)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.clicked.connect(lambda _checked=False, target=direction: self.move(target))
            controls.addWidget(button)
        restart = QPushButton("New game")
        restart.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        restart.clicked.connect(self.reset)
        controls.addWidget(restart)
        self.content.addLayout(controls)
        self.status = QLabel()
        self.content.addWidget(self.status)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.reset()

    def reset(self) -> None:
        self.board = [[0] * 4 for _ in range(4)]
        self.score = 0
        self._spawn()
        self._spawn()
        self._render()
        self.setFocus()

    def _spawn(self) -> None:
        empty = [(r, c) for r in range(4) for c in range(4) if not self.board[r][c]]
        if empty:
            row, column = random.choice(empty)
            self.board[row][column] = 4 if random.random() < 0.1 else 2

    def keyPressEvent(self, event) -> None:
        directions = {
            Qt.Key.Key_Left: "left",
            Qt.Key.Key_Right: "right",
            Qt.Key.Key_Up: "up",
            Qt.Key.Key_Down: "down",
        }
        direction = directions.get(event.key())
        if direction:
            self.move(direction)
            event.accept()
        else:
            super().keyPressEvent(event)

    def move(self, direction: str) -> None:
        old = [line[:] for line in self.board]
        self.board, changed = move_2048_board(self.board, direction)
        if changed:
            self.score += sum(self.board[r][c] for r in range(4) for c in range(4)) - sum(
                old[r][c] for r in range(4) for c in range(4)
            )
            self._spawn()
        self._render()

    def _render(self) -> None:
        colors = {
            0: "#242830", 2: "#d8dce2", 4: "#c5d5e5", 8: "#91a9c5",
            16: "#7894b4", 32: "#6682a2", 64: "#526f90", 128: "#ddc77c",
            256: "#d8b962", 512: "#d4a84e", 1024: "#d18f55", 2048: "#c97863",
        }
        for row in range(4):
            for column in range(4):
                value = self.board[row][column]
                tile = self.tiles[row][column]
                tile.setText(str(value) if value else "")
                tile.setStyleSheet(
                    f"background:{colors.get(value, '#b85f7b')};border-radius:8px;"
                    f"font-size:18pt;font-weight:700;color:{'#25303c' if value in {2, 4} else '#ffffff'};"
                )
        self.status.setText(f"Score · {self.score}")


class TicTacToe(GamePage):
    def __init__(self):
        super().__init__("Tic-Tac-Toe", "Take turns placing X and O. Get three in a row to win.")
        self.grid = QGridLayout()
        self.buttons: list[QPushButton] = []
        for index in range(9):
            button = QPushButton()
            button.setFixedSize(90, 90)
            button.setStyleSheet("font-size:28pt;font-weight:700;")
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.clicked.connect(lambda _checked=False, cell=index: self.play(cell))
            self.buttons.append(button)
            self.grid.addWidget(button, index // 3, index % 3)
        self.content.addLayout(self.grid, 0)
        row = QHBoxLayout()
        self.status = QLabel()
        reset = QPushButton("New game")
        reset.clicked.connect(self.reset)
        row.addWidget(self.status, 1)
        row.addWidget(reset)
        self.content.addLayout(row)
        self.reset()

    def reset(self) -> None:
        self.board = [""] * 9
        self.turn = "X"
        self.finished = False
        self.status.setText("X's turn")
        for button in self.buttons:
            button.setText("")
            button.setEnabled(True)

    def play(self, cell: int) -> None:
        if self.finished or self.board[cell]:
            return
        self.board[cell] = self.turn
        self.buttons[cell].setText(self.turn)
        wins = (
            (0, 1, 2), (3, 4, 5), (6, 7, 8),
            (0, 3, 6), (1, 4, 7), (2, 5, 8),
            (0, 4, 8), (2, 4, 6),
        )
        if any(all(self.board[index] == self.turn for index in line) for line in wins):
            self.status.setText(f"{self.turn} wins!")
            self.finished = True
        elif all(self.board):
            self.status.setText("It's a draw.")
            self.finished = True
        else:
            self.turn = "O" if self.turn == "X" else "X"
            self.status.setText(f"{self.turn}'s turn")
        if self.finished:
            for button in self.buttons:
                button.setEnabled(False)


class MemoryMatch(GamePage):
    ICONS = ("●", "▲", "■", "◆", "★", "♥", "☀", "☂")

    def __init__(self):
        super().__init__("Memory Match", "Find all matching pairs. Select two cards at a time.")
        self.grid = QGridLayout()
        self.cards: list[QPushButton] = []
        for index in range(16):
            card = QPushButton("?")
            card.setFixedSize(74, 62)
            card.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            card.clicked.connect(lambda _checked=False, cell=index: self.flip(cell))
            self.cards.append(card)
            self.grid.addWidget(card, index // 4, index % 4)
        self.content.addLayout(self.grid, 0)
        row = QHBoxLayout()
        self.status = QLabel()
        reset = QPushButton("New game")
        reset.clicked.connect(self.reset)
        row.addWidget(self.status, 1)
        row.addWidget(reset)
        self.content.addLayout(row)
        self.hide_timer = QTimer(self)
        self.hide_timer.setSingleShot(True)
        self.hide_timer.timeout.connect(self.hide_pair)
        self.reset()

    def reset(self) -> None:
        self.hide_timer.stop()
        self.values = list(self.ICONS) * 2
        random.shuffle(self.values)
        self.open_cards: list[int] = []
        self.matched: set[int] = set()
        for card in self.cards:
            card.setText("?")
            card.setEnabled(True)
        self.status.setText("Pairs · 0 / 8")

    def flip(self, index: int) -> None:
        if index in self.matched or index in self.open_cards or len(self.open_cards) >= 2:
            return
        self.cards[index].setText(self.values[index])
        self.open_cards.append(index)
        if len(self.open_cards) < 2:
            return
        first, second = self.open_cards
        if self.values[first] == self.values[second]:
            self.matched.update((first, second))
            self.cards[first].setEnabled(False)
            self.cards[second].setEnabled(False)
            self.open_cards.clear()
            pairs = len(self.matched) // 2
            self.status.setText(f"Pairs · {pairs} / 8" + (" · Complete!" if pairs == 8 else ""))
        else:
            self.status.setText("Not a match · try again")
            self.hide_timer.start(700)

    def hide_pair(self) -> None:
        for index in self.open_cards:
            self.cards[index].setText("?")
        self.open_cards.clear()
        self.status.setText(f"Pairs · {len(self.matched) // 2} / 8")


def create_game(desktop, game_id: str) -> QWidget:
    games = {
        "snake": SnakeGame,
        "game_2048": Game2048,
        "tictactoe": TicTacToe,
        "memory_match": MemoryMatch,
    }
    if game_id not in games:
        raise ValueError(f"Unknown HUMANITYOS game: {game_id}")
    return games[game_id]()
