
import requests
import re

LRCLIB_URL = "https://lrclib.net/api/get"


def fetch_lyrics(title, artist, duration):

    params = {
        "track_name": title,
        "artist_name": artist,
        "duration": round(duration)
    }

    headers = {
        "User-Agent": "STM32-OLED-Lyrics/1.0"
    }

    response = requests.get(
        LRCLIB_URL,
        params=params,
        headers=headers,
        timeout=15
    )

    if response.status_code == 404:
        print("No matching lyrics found.")
        return None

    response.raise_for_status()

    data = response.json()

    if not data.get("syncedLyrics"):
        print("Lyrics found, but they are not synchronized.")
        return None

    print(f"\nTrack: {data['trackName']}")
    print(f"Artist: {data['artistName']}")
    print(f"Word synchronized: {data['hasWordSync']}")

    return data["syncedLyrics"]


def parse_lyrics(synced_lyrics):

    pattern = re.compile(
        r"\[(\d{2}):(\d{2})(?:\.(\d{1,3}))?\](.*)"
    )

    lines = []

    for line in synced_lyrics.splitlines():

        match = pattern.match(line)

        if not match:
            continue

        minutes = int(match.group(1))
        seconds = int(match.group(2))

        fraction = match.group(3) or "0"
        milliseconds = int(fraction.ljust(3, "0"))

        timestamp = (
            minutes * 60 +
            seconds +
            milliseconds / 1000
        )

        text = match.group(4).strip()

        if text:
            lines.append({
                "time": timestamp,
                "text": text
            })

    return lines


if __name__ == "__main__":

    lyrics = fetch_lyrics(
        title="Exhausted",
        artist="Lxst",
        duration=145
    )

    if lyrics:

        parsed = parse_lyrics(lyrics)

        print("\n========== SYNCHRONIZED LYRICS ==========")

        for line in parsed:
            minutes = int(line["time"]) // 60
            seconds = int(line["time"]) % 60

            print(
                f"[{minutes:02}:{seconds:02}] "
                f"{line['text']}"
            )
