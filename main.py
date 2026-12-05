import sys

from PySide6.QtWidgets import QApplication

from ui.main_window import MainWindow
from services.spotify_service import SpotifyWorker


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Spotify Lyrics")

    window = MainWindow()
    worker = SpotifyWorker()

    worker.track_changed.connect(window.on_track_changed)
    worker.playback_updated.connect(window.on_playback_updated)

    worker.start()

    app.aboutToQuit.connect(worker.stop)
    app.aboutToQuit.connect(lambda: worker.wait(2000))

    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()