
import asyncio

from winsdk.windows.media.control import (
    GlobalSystemMediaTransportControlsSessionManager
)


async def main():

    manager = await (
        GlobalSystemMediaTransportControlsSessionManager.request_async()
    )

    print("Spotify OLED - Media Detector")
    print("=" * 40)

    while True:

        session = manager.get_current_session()

        if session is None:
            print("\rNo active media session", end="", flush=True)
            await asyncio.sleep(1)
            continue

        # Get track information
        media = await session.try_get_media_properties_async()

        # Get playback state
        playback = session.get_playback_info()

        # Get playback timeline
        timeline = session.get_timeline_properties()

        title = media.title
        artist = media.artist
        status = playback.playback_status.name

        position = timeline.position.total_seconds()
        duration = (
            timeline.end_time - timeline.start_time
        ).total_seconds()

        current = int(position)
        total = int(duration)

        def format_time(seconds):
            minutes = seconds // 60
            seconds = seconds % 60
            return f"{minutes:02}:{seconds:02}"

        print("\033[H\033[J", end="")

        print("========== SPOTIFY DETECTOR ==========")
        print(f"Track:    {title}")
        print(f"Artist:   {artist}")
        print(f"Status:   {status}")
        print(f"Position: {format_time(current)}")
        print(f"Duration: {format_time(total)}")
        print("======================================")

        await asyncio.sleep(0.5)


if __name__ == "__main__":
    asyncio.run(main())
