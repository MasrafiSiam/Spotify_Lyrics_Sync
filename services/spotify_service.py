import asyncio
import time
from datetime import datetime, timezone

from PySide6.QtCore import QThread, Signal

from winsdk.windows.media.control import (
    GlobalSystemMediaTransportControlsSessionManager as SessionManager,
)

from lyrics_engine import fetch_lyrics, parse_lyrics

POLL_INTERVAL = 0.25  # seconds; the UI interpolates in between


class SpotifyWorker(QThread):
    """
    Emits two light signals instead of one heavy one:

    track_changed(dict)    -> only when the track changes (carries lyrics)
    playback_updated(dict) -> small dict of numbers, every poll
    """

    track_changed = Signal(dict)
    playback_updated = Signal(dict)

    def __init__(self):
        super().__init__()
        self.running = True
        self._cache = {}          # track_key -> parsed lyrics
        self._lyrics_task = None
        self._was_connected = None

    def stop(self):
        self.running = False
        self.requestInterruption()

    # -------------------------------------------------
    # helpers
    # -------------------------------------------------

    @staticmethod
    def pick_session(manager):
        """Prefer the Spotify session over whatever Windows calls 'current'."""
        try:
            for session in manager.get_sessions():
                if "spotify" in session.source_app_user_model_id.lower():
                    return session
        except Exception:
            pass
        return manager.get_current_session()

    @staticmethod
    def read_position(timeline, playing, duration):
        """
        SMTC reports the position *as of last_updated_time*, not as of now.
        Adding the age of that snapshot removes most of the sync lag.
        """
        position = (timeline.position - timeline.start_time).total_seconds()

        if playing:
            try:
                age = (
                    datetime.now(timezone.utc) - timeline.last_updated_time
                ).total_seconds()
                if age > 0:
                    position += age
            except Exception:
                pass

        position = max(0.0, position)
        if duration > 0:
            position = min(position, duration)
        return position

    async def load_lyrics(self, key, title, artist, duration):
        """Runs as a background task so playback updates never stall."""
        lyrics = self._cache.get(key)

        if lyrics is None:
            lyrics = []
            try:
                raw = await asyncio.to_thread(
                    fetch_lyrics, title, artist, duration
                )
                if raw:
                    lyrics = parse_lyrics(raw)
            except Exception as error:
                print(f"Lyrics error: {error}")
            self._cache[key] = lyrics

        self.track_changed.emit({
            "connected": True,
            "key": key,
            "title": title,
            "artist": artist,
            "lyrics": lyrics,
            "loading": False,
        })

    def emit_disconnected(self):
        if self._was_connected is False:
            return
        self._was_connected = False
        self.track_changed.emit({
            "connected": False,
            "key": None,
            "title": "No track playing",
            "artist": "Waiting for Spotify...",
            "lyrics": [],
            "loading": False,
        })
        self.playback_updated.emit({
            "connected": False,
            "status": "WAITING",
            "playing": False,
            "position": 0.0,
            "duration": 0.0,
            "stamp": time.monotonic(),
        })

    # -------------------------------------------------
    # main loop
    # -------------------------------------------------

    async def monitor(self):
        manager = await SessionManager.request_async()
        current_key = None

        while self.running and not self.isInterruptionRequested():
            session = self.pick_session(manager)

            if session is None:
                self.emit_disconnected()
                await asyncio.sleep(0.5)
                continue

            try:
                media = await session.try_get_media_properties_async()
                playback = session.get_playback_info()
                timeline = session.get_timeline_properties()

                title = media.title or ""
                artist = media.artist or ""
                status = playback.playback_status.name
                playing = status == "PLAYING"

                duration = max(
                    0.0,
                    (timeline.end_time - timeline.start_time).total_seconds(),
                )
                position = self.read_position(timeline, playing, duration)
                stamp = time.monotonic()

                key = (title, artist, round(duration))

                if key != current_key:
                    current_key = key
                    self._was_connected = True

                    if self._lyrics_task:
                        self._lyrics_task.cancel()

                    # Show the new title instantly, lyrics follow
                    self.track_changed.emit({
                        "connected": True,
                        "key": key,
                        "title": title,
                        "artist": artist,
                        "lyrics": [],
                        "loading": key not in self._cache,
                    })
                    self._lyrics_task = asyncio.create_task(
                        self.load_lyrics(key, title, artist, duration)
                    )

                self.playback_updated.emit({
                    "connected": True,
                    "status": status,
                    "playing": playing,
                    "position": position,
                    "duration": duration,
                    "stamp": stamp,
                })

            except Exception as error:
                print(f"Spotify monitoring error: {error}")

            await asyncio.sleep(POLL_INTERVAL)

        if self._lyrics_task:
            self._lyrics_task.cancel()

    def run(self):
        try:
            asyncio.run(self.monitor())
        except Exception as error:
            print(f"Spotify worker error: {error}")