
import sys
import time

from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QFrame,
)

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import (
    QPainter,
    QColor,
    QFont,
    QPen,
    QRadialGradient,
)


# =====================================================
# SPHERICAL LYRICS WIDGET
# =====================================================

class SphereLyricsWidget(QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.lyrics = []

        self.current_index = -1
        self.visual_index = -1.0

        self.setMinimumHeight(350)

        # 60 FPS animation
        self.animation_timer = QTimer(self)
        self.animation_timer.timeout.connect(
            self.animate_lyrics
        )
        self.animation_timer.start(16)

    def set_lyrics(self, lyrics):

        self.lyrics = [
            line["text"] for line in lyrics
        ]

        self.current_index = -1
        self.visual_index = -1.0

        self.update()

    def set_current_index(self, index):

        if not self.lyrics:
            return

        if index < 0:
            return

        if index >= len(self.lyrics):
            return

        self.current_index = index

    def animate_lyrics(self):

        if self.current_index < 0:
            return

        difference = (
            self.current_index - self.visual_index
        )

        if abs(difference) < 0.005:
            self.visual_index = float(
                self.current_index
            )
        else:
            # Smooth easing
            self.visual_index += difference * 0.16

        self.update()

    def paintEvent(self, event):

        painter = QPainter(self)

        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        painter.setRenderHint(
            QPainter.RenderHint.TextAntialiasing
        )

        center_x = self.width() / 2
        center_y = self.height() / 2

        # Background glow
        glow = QRadialGradient(
            center_x,
            center_y,
            self.width() * 0.55
        )

        glow.setColorAt(
            0.0,
            QColor("#102B39")
        )

        glow.setColorAt(
            0.5,
            QColor("#0D1821")
        )

        glow.setColorAt(
            1.0,
            QColor("#101820")
        )

        painter.fillRect(
            self.rect(),
            glow
        )

        if not self.lyrics:
            painter.setPen(QColor("#007ba7"))

            font = QFont("Segoe UI", 24)
            font.setBold(True)

            painter.setFont(font)

            painter.drawText(
                self.rect(),
                Qt.AlignmentFlag.AlignCenter,
                "Waiting for lyrics..."
            )

            return

        if self.visual_index < 0:
            painter.setPen(QColor("#007ba7"))

            painter.drawText(
                self.rect(),
                Qt.AlignmentFlag.AlignCenter,
                "Lyrics starting soon..."
            )

            return

        # Draw surrounding lyrics
        first_index = max(
            0,
            int(self.visual_index) - 5
        )

        last_index = min(
            len(self.lyrics),
            int(self.visual_index) + 7
        )

        for index in range(
            first_index,
            last_index
        ):

            distance = (
                index - self.visual_index
            )

            absolute_distance = abs(distance)

            # Vertical position
            y = (
                center_y + distance * 76
            )

            # Sphere depth effect
            depth = min(
                absolute_distance / 4.5,
                1.0
            )

            scale = 1.0 - (depth * 0.30)

            opacity = 1.0 - (
                depth * 0.78
            )

            # Slight horizontal curvature
            x_offset = (
                1 - __import__("math").cos(
                    distance * 0.25
                )
            ) * 95

            # Slight rotation
            rotation = distance * -2.5

            # Active lyric
            is_active = (
                round(self.visual_index) == index
            )

            if is_active:
                color = QColor("#ff2d95")
                font_size = 35
                weight = QFont.Weight.Bold

            else:
                if absolute_distance < 1.5:
                    color = QColor("#FFFFFF")
                else:
                    color = QColor("#007ba7")

                font_size = int(
                    29 - depth * 9
                )

                weight = QFont.Weight.Medium

            # Don't draw outside visible area
            if y < -100 or y > self.height() + 100:
                continue

            color.setAlphaF(
                max(0.12, opacity)
            )

            painter.save()

            painter.translate(
                center_x + x_offset,
                y
            )

            painter.rotate(rotation)
            painter.scale(scale, scale)

            font = QFont("Segoe UI")
            font.setPixelSize(font_size)
            font.setWeight(weight)

            painter.setFont(font)
            painter.setPen(color)

            # Active line gets a subtle glow
            if is_active:

                glow_pen = QPen(
                    QColor(255, 45, 149, 35)
                )

                glow_pen.setWidth(8)

                painter.setPen(glow_pen)

                painter.drawText(
                    -self.width() / 2,
                    -35,
                    self.width(),
                    70,
                    Qt.AlignmentFlag.AlignCenter
                    | Qt.TextFlag.TextWordWrap,
                    self.lyrics[index]
                )

                painter.setPen(QColor("#ff2d95"))

            else:
                painter.setPen(color)

            painter.drawText(
                -self.width() / 2,
                -35,
                self.width(),
                70,
                Qt.AlignmentFlag.AlignCenter
                | Qt.TextFlag.TextWordWrap,
                self.lyrics[index]
            )

            painter.restore()

        painter.end()


# =====================================================
# MAIN WINDOW
# =====================================================

class MainWindow(QMainWindow):

    def __init__(self):

        super().__init__()

        self.setWindowTitle("Lyrics")
        self.resize(1100, 850)
        self.setMinimumSize(800, 650)

        self.loaded_track = None

        # Smooth progress interpolation
        self.progress_start = 0.0
        self.progress_target = 0.0
        self.progress_duration = 0.20
        self.progress_start_time = time.monotonic()

        self.duration = 0.0
        self.playback_status = "WAITING"

        self.setup_ui()

        # 60 FPS progress animation
        self.progress_timer = QTimer(self)
        self.progress_timer.timeout.connect(
            self.animate_progress
        )
        self.progress_timer.start(16)

    # =================================================
    # UI SETUP
    # =================================================

    def setup_ui(self):

        central = QWidget()
        central.setObjectName("central")

        self.setCentralWidget(central)

        main_layout = QVBoxLayout(central)

        main_layout.setContentsMargins(
            55, 35, 55, 30
        )

        main_layout.setSpacing(25)

        # ---------------------------------------------
        # APPLICATION THEME
        # ---------------------------------------------

        self.setStyleSheet("""
            QMainWindow {
                background-color: #0a0a0a;
            }

            QWidget#central {
                background-color: #0a0a0a;
            }

            QLabel {
                color: #FFFFFF;
                font-family: 'Segoe UI';
            }

            QFrame#lyricsPanel {
                background-color: #101820;
                border: 1px solid #007ba7;
                border-radius: 28px;
            }

            QProgressBar {
                background-color: #17252D;
                border: none;
                border-radius: 5px;
                height: 9px;
            }

            QProgressBar::chunk {
                background: qlineargradient(
                    x1: 0, y1: 0,
                    x2: 1, y2: 0,
                    stop: 0 #007ba7,
                    stop: 0.55 #ff2d95,
                    stop: 1 #ff2d95
                );

                border-radius: 5px;
            }
        """)

        # ---------------------------------------------
        # HEADER
        # ---------------------------------------------

        header = QHBoxLayout()

        logo = QLabel("♫  LYRICS")

        logo.setStyleSheet("""
            color: #007ba7;
            font-size: 34px;
            font-weight: 900;
            letter-spacing: 4px;
        """)

        self.connection_status = QLabel(
            "●  WAITING FOR SPOTIFY"
        )

        self.connection_status.setStyleSheet("""
            color: #007ba7;
            font-size: 15px;
            font-weight: bold;
            letter-spacing: 1px;
        """)

        header.addWidget(logo)
        header.addStretch()
        header.addWidget(
            self.connection_status
        )

        main_layout.addLayout(header)

        # ---------------------------------------------
        # TRACK INFORMATION
        # ---------------------------------------------

        track_section = QVBoxLayout()
        track_section.setSpacing(8)

        self.track_title = QLabel(
            "No track playing"
        )

        self.track_title.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        self.track_title.setStyleSheet("""
            color: #FFFFFF;
            font-size: 46px;
            font-weight: 900;
        """)

        self.artist_name = QLabel(
            "Waiting for Spotify..."
        )

        self.artist_name.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        self.artist_name.setStyleSheet("""
            color: #007ba7;
            font-size: 25px;
            font-weight: 600;
        """)

        track_section.addWidget(
            self.track_title
        )

        track_section.addWidget(
            self.artist_name
        )

        main_layout.addLayout(track_section)

        # ---------------------------------------------
        # LYRICS PANEL
        # ---------------------------------------------

        lyrics_panel = QFrame()
        lyrics_panel.setObjectName(
            "lyricsPanel"
        )

        lyrics_layout = QVBoxLayout(
            lyrics_panel
        )

        lyrics_layout.setContentsMargins(
            12, 12, 12, 12
        )

        self.lyrics_view = SphereLyricsWidget()

        lyrics_layout.addWidget(
            self.lyrics_view
        )

        main_layout.addWidget(
            lyrics_panel,
            stretch=1
        )

        # ---------------------------------------------
        # PLAYBACK BAR
        # ---------------------------------------------

        self.progress = QProgressBar()

        self.progress.setRange(0, 10000)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)

        self.time_label = QLabel(
            "00:00 / 00:00"
        )

        self.time_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        self.time_label.setStyleSheet("""
            color: #007ba7;
            font-size: 19px;
            font-weight: bold;
        """)

        main_layout.addWidget(
            self.progress
        )

        main_layout.addWidget(
            self.time_label
        )

        # ---------------------------------------------
        # FOOTER
        # ---------------------------------------------

        footer = QLabel(
            "SYNCHRONIZED WITH SPOTIFY"
        )

        footer.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        footer.setStyleSheet("""
            color: #ff2d95;
            font-size: 13px;
            font-weight: bold;
            letter-spacing: 4px;
        """)

        main_layout.addWidget(footer)

    # =================================================
    # PROGRESS ANIMATION
    # =================================================

    def get_display_position(self):

        elapsed = (
            time.monotonic()
            - self.progress_start_time
        )

        fraction = min(
            elapsed / self.progress_duration,
            1.0
        )

        return (
            self.progress_start
            + (
                self.progress_target
                - self.progress_start
            ) * fraction
        )

    def animate_progress(self):

        position = self.get_display_position()

        duration = self.duration

        if duration > 0:

            progress_value = int(
                (position / duration) * 10000
            )

            progress_value = max(
                0,
                min(10000, progress_value)
            )

        else:
            progress_value = 0

        self.progress.setValue(
            progress_value
        )

        minutes = int(position // 60)
        seconds = int(position % 60)

        total_minutes = int(duration // 60)
        total_seconds = int(duration % 60)

        self.time_label.setText(
            f"{minutes:02}:{seconds:02}"
            f" / "
            f"{total_minutes:02}:{total_seconds:02}"
        )

    # =================================================
    # UPDATE SPOTIFY INFORMATION
    # =================================================

    def update_spotify(self, data):

        self.track_title.setText(
            data["title"]
        )

        self.artist_name.setText(
            data["artist"]
        )

        # ---------------------------------------------
        # CONNECTION STATUS
        # ---------------------------------------------

        if data["connected"]:

            self.connection_status.setText(
                f"●  {data['status']}"
            )

            self.playback_status = data["status"]

            self.connection_status.setStyleSheet("""
                color: #ff2d95;
                font-size: 15px;
                font-weight: bold;
                letter-spacing: 1px;
            """)

        else:

            self.connection_status.setText(
                "●  WAITING FOR SPOTIFY"
            )

            self.playback_status = "WAITING"

            self.connection_status.setStyleSheet("""
                color: #007ba7;
                font-size: 15px;
                font-weight: bold;
                letter-spacing: 1px;
            """)

        # ---------------------------------------------
        # SMOOTH PROGRESS TARGET
        # ---------------------------------------------

        position = max(
            0.0,
            float(data["position"])
        )

        self.duration = max(
            0.0,
            float(data["duration"])
        )

        # Continue from the currently displayed value
        self.progress_start = (
            self.get_display_position()
        )

        self.progress_target = position

        self.progress_start_time = (
            time.monotonic()
        )

        # ---------------------------------------------
        # LYRICS
        # ---------------------------------------------

        lyrics = data["lyrics"]

        line_index = data["line_index"]

        track_key = (
            data["title"],
            data["artist"]
        )

        # Rebuild only when the track changes
        if track_key != self.loaded_track:

            self.loaded_track = track_key

            self.lyrics_view.set_lyrics(
                lyrics
            )

        # Update active line
        self.lyrics_view.set_current_index(
            line_index
        )
