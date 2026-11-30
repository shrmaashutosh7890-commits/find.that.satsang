
import json
from pathlib import Path
from youtube_transcript_api import YouTubeTranscriptApi

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
VIDEOS_FILE = DATA_DIR / "videos.json"
TRANSCRIPTS_FILE = DATA_DIR / "transcripts.json"

TARGET_CHANNELS = [
    "Bhajan Marg",
    "Shri Hit Radha Kripa",
    "Sadhan Path",
]

TARGET_PER_CHANNEL = 50
MAX_CANDIDATES_PER_CHANNEL = 200


def read_json(path, default):
    if not path.exists():
        return default

    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def get_list(data, key):
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        value = data.get(key, [])
        return value if isinstance(value, list) else []
    return []


def convert_transcript(fetched):
    # Compatible with current youtube-transcript-api results.
    if hasattr(fetched, "to_raw_data"):
        fetched = fetched.to_raw_data()

    segments = []

    for item in fetched:
        if isinstance(item, dict):
            start = item.get("start", 0)
            duration = item.get("duration", 0)
            text = item.get("text", "")
        else:
            start = getattr(item, "start", 0)
            duration = getattr(item, "duration", 0)
            text = getattr(item, "text", "")

        if text:
            segments.append({
                "start": float(start),
                "duration": float(duration),
                "text": str(text).strip(),
            })

    return segments


def main():
    videos_data = read_json(VIDEOS_FILE, {"videos": []})
    transcripts_data = read_json(
        TRANSCRIPTS_FILE, {"transcripts": []}
    )

    videos = get_list(videos_data, "videos")
    transcripts = get_list(transcripts_data, "transcripts")

    existing_ids = {
        item.get("video_id")
        for item in transcripts
        if item.get("video_id")
    }

    api = YouTubeTranscriptApi()
    added_by_channel = {name: 0 for name in TARGET_CHANNELS}

    for channel in TARGET_CHANNELS:
        candidates = [
            video for video in videos
            if video.get("channel", video.get("channel_name", "")).strip()
            == channel
        ]

        candidates = candidates[:MAX_CANDIDATES_PER_CHANNEL]

        # Prefer videos that do not already have a transcript.
        candidates = [
            video for video in candidates
            if video.get("video_id") not in existing_ids
        ]

        print(f"\n{channel}: checking {len(candidates)} videos...")

        for video in candidates:
            if added_by_channel[channel] >= TARGET_PER_CHANNEL:
                break

            video_id = video.get("video_id")
            if not video_id:
                continue

            try:
                fetched = api.fetch(video_id, languages=["hi", "en"])
                segments = convert_transcript(fetched)

                if not segments:
                    print(f"  No usable captions: {video_id}")
                    continue

                transcripts.append({
                    "video_id": video_id,
                    "title": video.get("title", ""),
                    "url": video.get(
                        "url",
                        f"https://www.youtube.com/watch?v={video_id}"
                    ),
                    "channel": channel,
                    "segments": segments,
                })

                existing_ids.add(video_id)
                added_by_channel[channel] += 1
                with TRANSCRIPTS_FILE.open("w", encoding="utf-8") as file:
                    json.dump(
                        {"transcripts": transcripts},
                        file,
                        ensure_ascii=False,
                        indent=2
                    )

                print(
                    f"  Added {added_by_channel[channel]}/"
                    f"{TARGET_PER_CHANNEL}: {video.get('title', video_id)}"
                )

            
            
            except Exception as error:
                error_name = type(error).__name__

                if error_name in ("IpBlocked", "RequestBlocked"):
                    print("\nYouTube has blocked requests from this IP.")
                    print("Stopping downloads to avoid repeated requests.")
                    return

                print(f"  Skipped {video_id}: {error_name}")

    TRANSCRIPTS_FILE.parent.mkdir(parents=True, exist_ok=True)

    with TRANSCRIPTS_FILE.open("w", encoding="utf-8") as file:
        json.dump(
            {"transcripts": transcripts},
            file,
            ensure_ascii=False,
            indent=2,
        )

    print("\nFinished!")
    for channel, count in added_by_channel.items():
        print(f"{channel}: {count} new transcripts added")

    print(f"Total transcripts now: {len(transcripts)}")
    print(f"Saved to: {TRANSCRIPTS_FILE}")


if __name__ == "__main__":
    main()
