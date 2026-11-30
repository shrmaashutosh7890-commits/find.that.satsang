import json
from pathlib import Path

from yt_dlp import YoutubeDL

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
CHANNELS_FILE = DATA_DIR / "channels.json"
VIDEOS_FILE = DATA_DIR / "videos.json"


def load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8-sig") as file:
            return json.load(file)
    except (OSError, json.JSONDecodeError):
        return default


def save_json(path, data):
    temp_path = path.with_suffix(".tmp")

    with open(temp_path, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)

    temp_path.replace(path)


def main():
    channels_data = load_json(CHANNELS_FILE, {"channels": []})
    videos_data = load_json(VIDEOS_FILE, {"videos": []})

    channels = channels_data.get("channels", [])
    existing_videos = videos_data.get("videos", [])

    if not channels:
        print("ERROR: No channels found in channels.json")
        return

    # Keep existing records, updating records by video ID.
    video_map = {}

    for video in existing_videos:
        if isinstance(video, dict) and video.get("video_id"):
            video_map[video["video_id"]] = video

    options = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": True,
        "ignoreerrors": True,
        "skip_download": True,
    }

    successful_channels = 0

    with YoutubeDL(options) as ydl:
        for channel in channels:
            name = channel.get("name", "Unknown channel")
            url = channel.get("url", "").strip()

            if not url:
                print("Skipping channel without URL:", name)
                continue

            print("\nReading video catalogue:", name)

            try:
                info = ydl.extract_info(url, download=False)

                if not info:
                    print("Could not read this channel.")
                    continue

                entries = info.get("entries") or []
                channel_count = 0

                for entry in entries:
                    if not entry:
                        continue

                    video_id = entry.get("id")

                    if not video_id:
                        continue

                    old = video_map.get(video_id, {})
                    title = entry.get("title") or old.get(
                        "title", "Untitled video"
                    )

                    thumbnail = (
                        entry.get("thumbnail")
                        or old.get("thumbnail_url")
                        or f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"
                    )

                    video_map[video_id] = {
                        **old,
                        "video_id": video_id,
                        "title": title,
                        "url": f"https://www.youtube.com/watch?v={video_id}",
                        "channel": name,
                        "channel_name": name,
                        "thumbnail_url": thumbnail,
                    }

                    channel_count += 1

                if channel_count:
                    successful_channels += 1

                print("Video entries found:", channel_count)

            except Exception as error:
                print(
                    "CHANNEL ERROR:",
                    name,
                    type(error).__name__,
                    str(error)[:250],
                )

    if successful_channels == 0:
        print("\nNo channel catalogue was refreshed.")
        print("Existing videos.json has been left unchanged.")
        return

    save_json(
        VIDEOS_FILE,
        {"videos": list(video_map.values())}
    )

    print("\nCatalogue refresh complete.")
    print("Channels read:", successful_channels)
    print("Total indexed videos:", len(video_map))
    print("Saved to:", VIDEOS_FILE)
    print("No transcript requests were made.")


if __name__ == "__main__":
    main()