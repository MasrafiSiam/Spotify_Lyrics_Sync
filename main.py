
import sys

from PySide6.QtWidgets import QApplication

from ui.main_window import MainWindow
from services.spotify_service import SpotifyWorker


def main():

    app = QApplication(sys.argv)

    app.setApplicationName("Spotify Lyrics")

    window = MainWindow()

    # Create Spotify background worker
    worker = SpotifyWorker()

    # Connect worker signals to GUI
    worker.updated.connect(
        window.update_spotify
    )

    # Start monitoring
    worker.start()

    # Safely stop worker when application closes
    app.aboutToQuit.connect(worker.stop)
    app.aboutToQuit.connect(
        lambda: worker.wait(2000)
    )

    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
