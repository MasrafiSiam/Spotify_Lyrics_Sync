
import asyncio

from PySide6.QtCore import QThread, Signal

from winsdk.windows.media.control import (
    GlobalSystemMediaTransportControlsSessionManager
)

from lyrics_engine import fetch_lyrics, parse_lyrics


class SpotifyWorker(QThread):
    updated = Signal(dict)

    def __init__(self):
        super().__init__()
        self.running = True

    def stop(self):
        self.running = False
        self.requestInterruption()

    @staticmethod
    def find_current_line(lyrics, position):
        current = -1

        for index, line in enumerate(lyrics):
            if position >= line["time"]:
                current = index
            else:
                break

        return current

    async def monitor(self):
        manager = await (
            GlobalSystemMediaTransportControlsSessionManager
            .request_async()
        )

        current_track = None
        lyrics = []

        while self.running and not self.isInterruptionRequested():

            session = manager.get_current_session()

            if session is None:
                self.updated.emit({
                    "connected": False,
                    "title": "No track playing",
                    "artist": "Waiting for Spotify...",
                    "status": "WAITING",
                    "previous": "",
                    "current": "Waiting for Spotify...",
                    "next": "",
                    "position": 0,
                    "duration": 0,
                    "lyrics": [],
                    "line_index": -1,
                })

                await asyncio.sleep(0.5)
                continue

            try:
                media = await session.try_get_media_properties_async()
                playback = session.get_playback_info()
                timeline = session.get_timeline_properties()

                title = media.title
                artist = media.artist
                status = playback.playback_status.name

                position = (
                    timeline.position - timeline.start_time
                ).total_seconds()

                duration = (
                    timeline.end_time - timeline.start_time
                ).total_seconds()

                position = max(0, position)
                duration = max(0, duration)

                track_key = (title, artist, round(duration))

                # Fetch lyrics when a new track starts
                if track_key != current_track:
                    current_track = track_key
                    lyrics = []

                    try:
                        raw_lyrics = await asyncio.to_thread(
                            fetch_lyrics,
                            title,
                            artist,
                            duration
                        )

                        if raw_lyrics:
                            lyrics = parse_lyrics(raw_lyrics)

                    except Exception as error:
                        print(f"Lyrics error: {error}")

                # Find currently active lyric
                line_index = self.find_current_line(
                    lyrics,
                    position
                )

                if line_index >= 0:
                    current_text = lyrics[line_index]["text"]

                    previous_text = (
                        lyrics[line_index - 1]["text"]
                        if line_index > 0 else ""
                    )

                    next_text = (
                        lyrics[line_index + 1]["text"]
                        if line_index + 1 < len(lyrics)
                        else ""
                    )

                elif lyrics:
                    current_text = "Lyrics starting soon..."
                    previous_text = ""
                    next_text = lyrics[0]["text"]

                else:
                    current_text = "No synchronized lyrics found"
                    previous_text = ""
                    next_text = ""

                self.updated.emit({
                    "connected": True,
                    "title": title,
                    "artist": artist,
                    "status": status,
                    "previous": previous_text,
                    "current": current_text,
                    "next": next_text,
                    "position": position,
                    "duration": duration,
                    "lyrics": lyrics,
                    "line_index": line_index,
                })

            except Exception as error:
                print(f"Spotify monitoring error: {error}")

            await asyncio.sleep(0.2)

    def run(self):
        try:
            asyncio.run(self.monitor())
        except Exception as error:
            print(f"Spotify worker error: {error}")
