import math
import time
from bisect import bisect_right

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QProgressBar, QFrame,
)
from PySide6.QtCore import Qt, QTimer, QSettings
from PySide6.QtGui import (
    QPainter, QColor, QFont, QRadialGradient, QShortcut, QKeySequence,
)

CYAN = QColor("#007ba7")
PINK = QColor("#ff2d95")
WHITE = QColor("#FFFFFF")


def lerp_color(a, b, t):
    t = max(0.0, min(1.0, t))
    return QColor(
        int(a.red() + (b.red() - a.red()) * t),
        int(a.green() + (b.green() - a.green()) * t),
        int(a.blue() + (b.blue() - a.blue()) * t),
    )


# =====================================================
# PLAYBACK CLOCK
# =====================================================

class PlaybackClock:
    """
    Local clock that runs between Spotify updates so the UI never waits
    for a poll. Small drift is corrected gradually, big jumps (seeks) snap.
    """

    SNAP_THRESHOLD = 0.35
    SLEW = 0.35

    def __init__(self):
        self.anchor_pos = 0.0
        self.anchor_time = time.monotonic()
        self.playing = False
        self.duration = 0.0

    def position(self):
        pos = self.anchor_pos
        if self.playing:
            pos += time.monotonic() - self.anchor_time
        if self.duration > 0:
            pos = min(pos, self.duration)
        return max(0.0, pos)

    def sync(self, position, duration, playing, stamp, force=False):
        self.duration = duration

        predicted = self.anchor_pos
        if self.playing:
            predicted += stamp - self.anchor_time

        error = position - predicted

        if (
            force
            or playing != self.playing
            or abs(error) > self.SNAP_THRESHOLD
        ):
            new_pos = position
        else:
            new_pos = predicted + error * self.SLEW

        self.anchor_pos = new_pos
        self.anchor_time = stamp
        self.playing = playing


# =====================================================
# SPHERICAL LYRICS WIDGET
# =====================================================

class SphereLyricsWidget(QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.texts = []
        self.times = []

        self.current_index = -1
        self.visual_index = 0.0
        self.message = "Waiting for Spotify..."

        self._last_tick = time.monotonic()
        self.setMinimumHeight(350)

    # ---------------- data ----------------

    def set_lyrics(self, lyrics):
        self.texts = [line["text"] for line in lyrics]
        self.times = [line["time"] for line in lyrics]
        self.current_index = -1
        self.visual_index = 0.0
        self.update()

    def set_message(self, message):
        self.message = message
        self.update()

    def set_position(self, position):
        """Called every frame with the interpolated playback time."""
        now = time.monotonic()
        dt = min(now - self._last_tick, 0.1)
        self._last_tick = now

        if not self.times:
            return

        self.current_index = bisect_right(self.times, position) - 1
        target = max(0, self.current_index)

        diff = target - self.visual_index

        if abs(diff) < 0.002:
            if self.visual_index == target:
                return
            self.visual_index = float(target)
        else:
            # frame-rate independent easing; faster for big jumps (seeks)
            speed = 10.0 + min(abs(diff), 8.0) * 2.0
            self.visual_index += diff * (1.0 - math.exp(-speed * dt))

        self.update()

    # ---------------- painting ----------------

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHints(
            QPainter.RenderHint.Antialiasing
            | QPainter.RenderHint.TextAntialiasing
        )

        cx = self.width() / 2
        cy = self.height() / 2

        glow = QRadialGradient(cx, cy, self.width() * 0.55)
        glow.setColorAt(0.0, QColor("#102B39"))
        glow.setColorAt(0.5, QColor("#0D1821"))
        glow.setColorAt(1.0, QColor("#101820"))
        painter.fillRect(self.rect(), glow)

        if not self.texts:
            painter.setPen(CYAN)
            font = QFont("Segoe UI", 24)
            font.setBold(True)
            painter.setFont(font)
            painter.drawText(
                self.rect(), Qt.AlignmentFlag.AlignCenter, self.message
            )
            return

        first = max(0, int(self.visual_index) - 5)
        last = min(len(self.texts), int(self.visual_index) + 7)

        font = QFont("Segoe UI")
        box_w = self.width()

        for index in range(first, last):
            distance = index - self.visual_index
            abs_d = abs(distance)

            y = cy + distance * 76
            if y < -100 or y > self.height() + 100:
                continue

            depth = min(abs_d / 4.5, 1.0)
            scale = 1.0 - depth * 0.30
            opacity = max(0.12, 1.0 - depth * 0.78)

            x_offset = (1 - math.cos(distance * 0.25)) * 95
            rotation = distance * -2.5

            # 1.0 when centered, 0.0 one line away: smooth highlight blend
            focus = max(0.0, 1.0 - abs_d)
            is_lit = self.current_index >= 0 or index > 0

            base = WHITE if abs_d < 1.5 else CYAN
            color = lerp_color(base, PINK, focus if self.current_index >= 0 else 0)
            color.setAlphaF(opacity)

            font.setPixelSize(int(29 - depth * 9 + focus * 6))
            font.setWeight(
                QFont.Weight.Bold if focus > 0.5 else QFont.Weight.Medium
            )
            painter.setFont(font)

            painter.save()
            painter.translate(cx + x_offset, y)
            painter.rotate(rotation)
            painter.scale(scale, scale)

            rect = (-box_w / 2, -35, box_w, 70)
            flags = (
                Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap
            )

            if focus > 0.3 and self.current_index >= 0:
                halo = QColor(255, 45, 149, int(34 * focus))
                painter.setPen(halo)
                for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
                    painter.drawText(
                        rect[0] + dx, rect[1] + dy, rect[2], rect[3],
                        flags, self.texts[index],
                    )

            painter.setPen(color)
            painter.drawText(*rect, flags, self.texts[index])
            painter.restore()

        painter.end()


# =====================================================
# MAIN WINDOW
# =====================================================

class MainWindow(QMainWindow):

    OFFSET_STEP = 0.1

    def __init__(self):
        super().__init__()

        self.setWindowTitle("Lyrics")
        self.resize(1100, 850)
        self.setMinimumSize(800, 650)

        self.settings = QSettings("SpotifyLyrics", "App")
        self.offset = float(self.settings.value("sync_offset", 0.0))

        self.clock = PlaybackClock()
        self.loaded_key = None

        self.setup_ui()

        QShortcut(QKeySequence("["), self, lambda: self.nudge(-self.OFFSET_STEP))
        QShortcut(QKeySequence("]"), self, lambda: self.nudge(self.OFFSET_STEP))
        QShortcut(QKeySequence("\\"), self, lambda: self.nudge(-self.offset))

        # One master 60 FPS timer drives progress AND lyrics
        self.frame_timer = QTimer(self)
        self.frame_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.frame_timer.timeout.connect(self.tick)
        self.frame_timer.start(16)

    # ---------------- UI ----------------

    def setup_ui(self):
        central = QWidget()
        central.setObjectName("central")
        self.setCentralWidget(central)

        layout = QVBoxLayout(central)
        layout.setContentsMargins(55, 35, 55, 30)
        layout.setSpacing(25)

        self.setStyleSheet("""
            QMainWindow, QWidget#central { background-color: #0a0a0a; }
            QLabel { color: #FFFFFF; font-family: 'Segoe UI'; }
            QFrame#lyricsPanel {
                background-color: #101820;
                border: 1px solid #007ba7;
                border-radius: 28px;
            }
            QProgressBar {
                background-color: #17252D; border: none;
                border-radius: 5px; height: 9px;
            }
            QProgressBar::chunk {
                background: qlineargradient(
                    x1:0, y1:0, x2:1, y2:0,
                    stop:0 #007ba7, stop:0.55 #ff2d95, stop:1 #ff2d95);
                border-radius: 5px;
            }
        """)

        header = QHBoxLayout()
        logo = QLabel("♫  LYRICS")
        logo.setStyleSheet(
            "color:#007ba7; font-size:34px; font-weight:900; letter-spacing:4px;"
        )
        self.connection_status = QLabel("●  WAITING FOR SPOTIFY")
        self.set_status_style(False)
        header.addWidget(logo)
        header.addStretch()
        header.addWidget(self.connection_status)
        layout.addLayout(header)

        self.track_title = QLabel("No track playing")
        self.track_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.track_title.setWordWrap(True)
        self.track_title.setStyleSheet(
            "color:#FFFFFF; font-size:42px; font-weight:900;"
        )

        self.artist_name = QLabel("Waiting for Spotify...")
        self.artist_name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.artist_name.setStyleSheet(
            "color:#007ba7; font-size:25px; font-weight:600;"
        )

        track_box = QVBoxLayout()
        track_box.setSpacing(8)
        track_box.addWidget(self.track_title)
        track_box.addWidget(self.artist_name)
        layout.addLayout(track_box)

        panel = QFrame()
        panel.setObjectName("lyricsPanel")
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(12, 12, 12, 12)
        self.lyrics_view = SphereLyricsWidget()
        panel_layout.addWidget(self.lyrics_view)
        layout.addWidget(panel, stretch=1)

        self.progress = QProgressBar()
        self.progress.setRange(0, 10000)
        self.progress.setTextVisible(False)
        layout.addWidget(self.progress)

        self.time_label = QLabel("00:00 / 00:00")
        self.time_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.time_label.setStyleSheet(
            "color:#007ba7; font-size:19px; font-weight:bold;"
        )
        layout.addWidget(self.time_label)

        self.footer = QLabel()
        self.footer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.footer.setStyleSheet(
            "color:#ff2d95; font-size:13px; font-weight:bold; letter-spacing:4px;"
        )
        layout.addWidget(self.footer)
        self.refresh_footer()

    def set_status_style(self, connected):
        color = "#ff2d95" if connected else "#007ba7"
        self.connection_status.setStyleSheet(
            f"color:{color}; font-size:15px; font-weight:bold; letter-spacing:1px;"
        )

    def refresh_footer(self):
        self.footer.setText(
            f"SYNC OFFSET {self.offset:+.1f}s    [ EARLIER   ] LATER   \\ RESET"
        )

    # ---------------- sync offset ----------------

    def nudge(self, delta):
        self.offset = round(self.offset + delta, 2)
        self.settings.setValue("sync_offset", self.offset)
        self.refresh_footer()

    # ---------------- per-frame ----------------

    def tick(self):
        position = self.clock.position()
        duration = self.clock.duration

        value = int(position / duration * 10000) if duration > 0 else 0
        self.progress.setValue(max(0, min(10000, value)))

        self.time_label.setText(
            f"{int(position // 60):02}:{int(position % 60):02}"
            f" / {int(duration // 60):02}:{int(duration % 60):02}"
        )

        # Positive offset = lyrics appear earlier
        self.lyrics_view.set_position(position + self.offset)

    # ---------------- signals from worker ----------------

    def on_track_changed(self, data):
        self.track_title.setText(data["title"])
        self.artist_name.setText(data["artist"])

        key = data["key"]
        if key != self.loaded_key or data["lyrics"]:
            self.loaded_key = key
            self.lyrics_view.set_lyrics(data["lyrics"])

        if not data["connected"]:
            self.lyrics_view.set_message("Waiting for Spotify...")
        elif data["loading"]:
            self.lyrics_view.set_message("Searching for lyrics...")
        elif not data["lyrics"]:
            self.lyrics_view.set_message("No synchronized lyrics found")

    def on_playback_updated(self, data):
        connected = data["connected"]
        self.connection_status.setText(
            f"●  {data['status']}" if connected else "●  WAITING FOR SPOTIFY"
        )
        self.set_status_style(connected)

        self.clock.sync(
            data["position"],
            data["duration"],
            data["playing"],
            data["stamp"],
        )