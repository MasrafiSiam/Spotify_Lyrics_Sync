
import asyncio

from winsdk.windows.media.control import (
    GlobalSystemMediaTransportControlsSessionManager
)

from lyrics_engine import fetch_lyrics, parse_lyrics


def format_time(seconds):
    seconds = max(0, int(seconds))
    return f"{seconds // 60:02}:{seconds % 60:02}"


def find_current_line(lyrics, position):
    current = -1

    for index, line in enumerate(lyrics):
        if position >= line["time"]:
            current = index
        else:
            break

    return current


async def main():

    manager = await (
        GlobalSystemMediaTransportControlsSessionManager
        .request_async()
    )

    print("Spotify Live Lyrics")
    print("Waiting for Spotify...")

    current_track = None
    lyrics = []
    last_display = None

    while True:

        session = manager.get_current_session()

        if session is None:
            await asyncio.sleep(0.5)
            continue

        media = await session.try_get_media_properties_async()
        playback = session.get_playback_info()
        timeline = session.get_timeline_properties()

        title = media.title
        artist = media.artist

        position = (
            timeline.position - timeline.start_time
        ).total_seconds()

        duration = (
            timeline.end_time - timeline.start_time
        ).total_seconds()

        status = playback.playback_status.name

        # Detect a new song
        track_key = (title, artist, round(duration))

        if track_key != current_track:

            current_track = track_key
            lyrics = []

            print(f"\nNew track: {title} - {artist}")
            print("Fetching synchronized lyrics...")

            try:
                raw_lyrics = await asyncio.to_thread(
                    fetch_lyrics,
                    title,
                    artist,
                    duration
                )

                if raw_lyrics:
                    lyrics = parse_lyrics(raw_lyrics)

                print(f"Loaded {len(lyrics)} lyric lines.")

            except Exception as error:
                print(f"Lyrics error: {error}")

            last_display = None

        # Find active lyric
        line_index = find_current_line(lyrics, position)

        if line_index >= 0:
            current_text = lyrics[line_index]["text"]
        else:
            current_text = "Waiting for lyrics..."

        display_key = (status, line_index)

        # Refresh only when something changes
        if display_key != last_display:

            print("\033[2J\033[H", end="")

            print("========== SPOTIFY LIVE LYRICS ==========")
            print(f"Track:    {title}")
            print(f"Artist:   {artist}")
            print(f"Status:   {status}")
            print(
                f"Position: {format_time(position)} / "
                f"{format_time(duration)}"
            )

            print("\n--------------- LYRICS ------------------")
            print(current_text)
            print("-----------------------------------------")

            if line_index + 1 < len(lyrics):
                print("\nNEXT:")
                print(lyrics[line_index + 1]["text"])

            last_display = display_key

        await asyncio.sleep(0.15)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nLyrics synchronization stopped.")
