
import json
import time
from pathlib import Path

from yt_dlp import YoutubeDL
from youtube_transcript_api import YouTubeTranscriptApi


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

CHANNELS_FILE = DATA_DIR / "channels.json"
VIDEOS_FILE = DATA_DIR / "videos.json"
TRANSCRIPTS_FILE = DATA_DIR / "transcripts.json"

MAX_VIDEOS_PER_CHANNEL = None
LANGUAGES = ["hi", "en", "hi-IN", "en-IN"]


def load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as file:
            return json.load(file)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)


def get_channel_videos(channel):
    options = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": True,
        "ignoreerrors": True,
        "skip_download": True
    }

    videos = []

    try:
        with YoutubeDL(options) as ydl:
            info = ydl.extract_info(channel["url"], download=False)

        if not info:
            print("Could not read channel:", channel["name"])
            return videos

        entries = info.get("entries") or []

        for entry in entries:
            if not entry:
                continue

            video_id = entry.get("id")
            if not video_id:
                continue

            videos.append({
                "video_id": video_id,
                "title": entry.get("title") or "Untitled video",
                "url": "https://www.youtube.com/watch?v=" + video_id,
                "channel": channel["name"]
            })

    except Exception as error:
        print("Channel error:", channel["name"], error)

    return videos



def get_transcript(video_id):
    api = YouTubeTranscriptApi()

    try:
        transcript = api.fetch(
            video_id,
            languages=LANGUAGES
        )

        segments = []

        for item in transcript:
            segments.append({
                "start": round(float(item.start), 2),
                "duration": round(float(item.duration), 2),
                "text": item.text
            })

        return segments

    except Exception as error:
        print(
            "TRANSCRIPT ERROR:",
            video_id,
            type(error).__name__,
            str(error)[:250]
        )
        return []


def main():
    DATA_DIR.mkdir(exist_ok=True)

    config = load_json(CHANNELS_FILE, {"channels": []})
    channels = config.get("channels", [])

    if not channels:
        print("No channels found in data/channels.json")
        return

    videos_by_id = {}
    transcripts_by_id = {}

    for item in load_json(VIDEOS_FILE, {"videos": []}).get("videos", []):
        if item.get("video_id"):
            videos_by_id[item["video_id"]] = item

    for item in load_json(
        TRANSCRIPTS_FILE, {"transcripts": []}
    ).get("transcripts", []):
        if item.get("video_id"):
            transcripts_by_id[item["video_id"]] = item

    for channel in channels:
        print("\nReading channel:", channel["name"])

        channel_videos = get_channel_videos(channel)

        if not channel_videos:
            print("No videos retrieved for this channel.")
            continue

        print("Videos found:", len(channel_videos))

        for video in channel_videos:
            video_id = video["video_id"]
            videos_by_id[video_id] = video

            if video_id in transcripts_by_id:
                print("Transcript already saved:", video["title"])
                continue

            print("Reading transcript:", video["title"])

            segments = get_transcript(video_id)

            if segments:
                transcripts_by_id[video_id] = {
                    **video,
                    "segments": segments,
                    "language_note": "Retrieved transcript"
                }

                print("Transcript saved:", len(segments), "segments")
            else:
                print("No accessible transcript for this video.")

            # Avoid making requests too quickly.
            time.sleep(1)

            save_json(
                VIDEOS_FILE,
                {"videos": list(videos_by_id.values())}
            )

            save_json(
                TRANSCRIPTS_FILE,
                {"transcripts": list(transcripts_by_id.values())}
            )

    print("\nIndexing finished.")
    print("Videos saved:", len(videos_by_id))
    print("Transcripts saved:", len(transcripts_by_id))
    print("Files are in:", DATA_DIR)


if __name__ == "__main__":
    main()
