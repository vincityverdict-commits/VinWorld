from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import QDateTime, QElapsedTimer, QTimer, Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)


class ClockApp(QWidget):
    def __init__(self, desktop):
        super().__init__()
        self.desktop = desktop
        layout = QVBoxLayout(self)
        self.time_label = QLabel()
        self.time_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.time_label.setStyleSheet("font-size:38pt;font-weight:650;")
        self.date_label = QLabel()
        self.date_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.date_label.setStyleSheet(f"color:{desktop.palette['muted']};font-size:13pt;")
        layout.addStretch(1)
        layout.addWidget(self.time_label)
        layout.addWidget(self.date_label)
        layout.addSpacing(24)
        self.stopwatch = QLabel("00:00.0")
        self.stopwatch.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.stopwatch.setStyleSheet("font-size:26pt;")
        layout.addWidget(self.stopwatch)
        controls = QHBoxLayout()
        self.toggle = QPushButton("Start stopwatch")
        reset = QPushButton("Reset")
        self.toggle.clicked.connect(self.toggle_stopwatch)
        reset.clicked.connect(self.reset_stopwatch)
        controls.addStretch(1)
        controls.addWidget(self.toggle)
        controls.addWidget(reset)
        controls.addStretch(1)
        layout.addLayout(controls)
        timer_row = QHBoxLayout()
        self.timer_minutes = QSpinBox()
        self.timer_minutes.setRange(1, 5999)
        self.timer_minutes.setValue(5)
        self.timer_minutes.setSuffix(" min")
        self.countdown_label = QLabel("Timer ready")
        self.countdown_button = QPushButton("Start timer")
        self.countdown_button.clicked.connect(self.toggle_countdown)
        timer_row.addWidget(self.timer_minutes)
        timer_row.addWidget(self.countdown_label, 1)
        timer_row.addWidget(self.countdown_button)
        layout.addLayout(timer_row)
        self.countdown_timer = QTimer(self)
        self.countdown_timer.timeout.connect(self.tick_countdown)
        self.countdown_remaining = 0
        alarm_row = QHBoxLayout()
        self.alarm_time = QTimeEdit()
        self.alarm_time.setDisplayFormat("HH:mm")
        self.alarm_time.setTime(self.alarm_time.time().addSecs(60))
        self.alarm_status = QLabel("No alarm scheduled")
        self.alarm_button = QPushButton("Set alarm")
        self.alarm_button.clicked.connect(self.set_alarm)
        self.cancel_alarm_button = QPushButton("Cancel")
        self.cancel_alarm_button.clicked.connect(self.cancel_alarm)
        alarm_row.addWidget(self.alarm_time)
        alarm_row.addWidget(self.alarm_status, 1)
        alarm_row.addWidget(self.alarm_button)
        alarm_row.addWidget(self.cancel_alarm_button)
        layout.addLayout(alarm_row)
        self.alarm_at = None
        self.alarm_timer = QTimer(self)
        self.alarm_timer.timeout.connect(self.check_alarm)
        self.alarm_timer.start(1000)
        layout.addStretch(1)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_clock)
        self.timer.start(250)
        self.elapsed = QElapsedTimer()
        self.elapsed_ms = 0
        self.running = False
        self.update_clock()

    def update_clock(self) -> None:
        now = datetime.now()
        self.time_label.setText(now.strftime("%H:%M:%S"))
        self.date_label.setText(now.strftime("%A, %B %d, %Y"))
        milliseconds = self.elapsed_ms + (self.elapsed.elapsed() if self.running else 0)
        minutes, remaining = divmod(milliseconds // 100, 600)
        seconds = remaining // 10
        tenths = remaining % 10
        self.stopwatch.setText(f"{minutes:02d}:{seconds:02d}.{tenths}")

    def toggle_stopwatch(self) -> None:
        if self.running:
            self.elapsed_ms += self.elapsed.elapsed()
            self.running = False
            self.toggle.setText("Resume stopwatch")
        else:
            self.elapsed.start()
            self.running = True
            self.toggle.setText("Pause stopwatch")

    def reset_stopwatch(self) -> None:
        self.elapsed_ms = 0
        self.running = False
        self.toggle.setText("Start stopwatch")
        self.update_clock()

    def toggle_countdown(self) -> None:
        if self.countdown_timer.isActive():
            self.countdown_timer.stop()
            self.countdown_button.setText("Resume timer")
            return
        if self.countdown_remaining <= 0:
            self.countdown_remaining = self.timer_minutes.value() * 60
        self.countdown_button.setText("Pause timer")
        self.update_countdown()
        self.countdown_timer.start(1000)

    def tick_countdown(self) -> None:
        self.countdown_remaining -= 1
        self.update_countdown()
        if self.countdown_remaining <= 0:
            self.countdown_timer.stop()
            self.countdown_button.setText("Start timer")
            self.desktop.notify("Timer complete", "Your HUMANITYOS countdown has finished.")

    def update_countdown(self) -> None:
        minutes, seconds = divmod(max(self.countdown_remaining, 0), 60)
        self.countdown_label.setText(f"{minutes:02d}:{seconds:02d} remaining")

    def set_alarm(self) -> None:
        now = QDateTime.currentDateTime()
        alarm_at = QDateTime(now.date(), self.alarm_time.time())
        if alarm_at <= now:
            alarm_at = alarm_at.addDays(1)
        self.alarm_at = alarm_at
        self.alarm_status.setText(f"Alarm set for {alarm_at.toString('ddd HH:mm')}")

    def cancel_alarm(self) -> None:
        self.alarm_at = None
        self.alarm_status.setText("No alarm scheduled")

    def check_alarm(self) -> None:
        if self.alarm_at is None or QDateTime.currentDateTime() < self.alarm_at:
            return
        fired_at = self.alarm_at.toString("HH:mm")
        self.cancel_alarm()
        self.desktop.notify("Alarm", f"Your HUMANITYOS alarm for {fired_at} is due.")
