from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMessageBox,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)


class MusicPlayerApp(QWidget):
    SUPPORTED_AUDIO = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".wma"}

    def __init__(self, desktop):
        super().__init__()
        self.database = desktop.database
        self.profile_id = desktop.profile.profile_id
        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.player.setAudioOutput(self.audio)
        self.audio.setVolume(0.7)
        layout = QVBoxLayout(self)
        heading = QLabel("Music Player")
        heading.setStyleSheet("font-size:19pt;font-weight:650;")
        layout.addWidget(heading)
        toolbar = QHBoxLayout()
        add = QPushButton("Add music")
        add.setObjectName("accentButton")
        remove = QPushButton("Remove selected")
        add.clicked.connect(self.add_music)
        remove.clicked.connect(self.remove_selected)
        toolbar.addWidget(add)
        toolbar.addWidget(remove)
        toolbar.addStretch(1)
        toolbar.addWidget(QLabel("Volume"))
        self.volume = QSlider()
        self.volume.setOrientation(Qt.Orientation.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setValue(70)
        self.volume.valueChanged.connect(lambda value: self.audio.setVolume(value / 100))
        self.volume.setMaximumWidth(140)
        toolbar.addWidget(self.volume)
        layout.addLayout(toolbar)
        self.tracks = QListWidget()
        self.tracks.itemDoubleClicked.connect(lambda _item: self.play_selected())
        layout.addWidget(self.tracks, 1)
        controls = QHBoxLayout()
        self.previous_button = QPushButton("Previous")
        self.play_button = QPushButton("Play")
        self.next_button = QPushButton("Next")
        self.status = QLabel("Choose local audio files to create your library.")
        self.status.setWordWrap(True)
        self.previous_button.clicked.connect(self.previous)
        self.play_button.clicked.connect(self.toggle_play)
        self.next_button.clicked.connect(self.next)
        controls.addWidget(self.previous_button)
        controls.addWidget(self.play_button)
        controls.addWidget(self.next_button)
        controls.addWidget(self.status, 1)
        layout.addLayout(controls)
        self.player.mediaStatusChanged.connect(self.media_status_changed)
        self.player.errorOccurred.connect(self.media_error)
        self.refresh()

    def refresh(self) -> None:
        selected = self.tracks.currentRow()
        self.tracks.clear()
        for track in self.database.music_tracks(self.profile_id):
            path = Path(str(track["path"]))
            status = "" if path.is_file() else " · file missing"
            self.tracks.addItem(f"{path.name}{status}")
            self.tracks.item(self.tracks.count() - 1).setData(256, int(track["id"]))
            self.tracks.item(self.tracks.count() - 1).setToolTip(str(path))
        if self.tracks.count():
            self.tracks.setCurrentRow(min(max(0, selected), self.tracks.count() - 1))

    def add_music(self) -> None:
        filenames, _ = QFileDialog.getOpenFileNames(
            self,
            "Add local audio",
            str(Path.home()),
            "Audio files (*.mp3 *.wav *.m4a *.aac *.flac *.ogg *.wma)",
        )
        for filename in filenames:
            path = Path(filename).resolve()
            if path.is_file() and path.suffix.casefold() in self.SUPPORTED_AUDIO:
                self.database.add_music_track(self.profile_id, str(path))
        self.refresh()
        if filenames:
            self.status.setText(f"Music library updated · {len(self.database.music_tracks(self.profile_id))} track(s)")

    def _track_paths(self) -> list[tuple[int, Path]]:
        return [
            (int(track["id"]), Path(str(track["path"])))
            for track in self.database.music_tracks(self.profile_id)
        ]

    def play_selected(self) -> None:
        paths = self._track_paths()
        index = self.tracks.currentRow()
        if not 0 <= index < len(paths):
            self.status.setText("Select a track first.")
            return
        _track_id, path = paths[index]
        if not path.is_file():
            self.status.setText(f"File not found: {path}")
            return
        self.player.setSource(QUrl.fromLocalFile(str(path)))
        self.player.play()
        self.play_button.setText("Pause")
        self.status.setText(path.name)

    def toggle_play(self) -> None:
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
            self.play_button.setText("Play")
        elif self.player.source().isValid():
            self.player.play()
            self.play_button.setText("Pause")
        else:
            self.play_selected()

    def previous(self) -> None:
        if self.tracks.count():
            self.tracks.setCurrentRow((self.tracks.currentRow() - 1) % self.tracks.count())
            self.play_selected()

    def next(self) -> None:
        if self.tracks.count():
            self.tracks.setCurrentRow((self.tracks.currentRow() + 1) % self.tracks.count())
            self.play_selected()

    def media_status_changed(self, status) -> None:
        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            self.next()

    def media_error(self, _error, message: str) -> None:
        if message:
            self.status.setText(f"Playback error: {message}")
            self.play_button.setText("Play")

    def remove_selected(self) -> None:
        item = self.tracks.currentItem()
        if item is None:
            return
        track_id = int(item.data(256))
        current = self.player.source().toLocalFile()
        paths = dict(self._track_paths())
        if str(paths.get(track_id, "")) == current:
            self.player.stop()
            self.player.setSource(QUrl())
        self.database.remove_music_track(self.profile_id, track_id)
        self.refresh()

    def closeEvent(self, event) -> None:
        self.player.stop()
        event.accept()
