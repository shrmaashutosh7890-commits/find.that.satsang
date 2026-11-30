
import json
import time
from pathlib import Path

from fetch_transcripts import get_transcript

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

VIDEOS_FILE = DATA_DIR / "videos.json"
TRANSCRIPTS_FILE = DATA_DIR / "transcripts.json"

# Maximum number of NEW transcripts to save per run.
BATCH_SIZE = 10

# Delay between transcript requests.
REQUEST_DELAY = 2


def load_json(path):
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def save_json(path, data):
    temp_path = path.with_suffix(".tmp")

    with open(temp_path, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)

    # Replace the original only after the temporary file is written.
    temp_path.replace(path)


def main():
    if not VIDEOS_FILE.exists():
        print("ERROR: videos.json was not found.")
        return

    if not TRANSCRIPTS_FILE.exists():
        print("ERROR: transcripts.json was not found.")
        return

    videos_data = load_json(VIDEOS_FILE)
    transcripts_data = load_json(TRANSCRIPTS_FILE)

    videos = videos_data.get("videos", [])
    transcripts = transcripts_data.get("transcripts", [])

    saved_ids = {
        item.get("video_id")
        for item in transcripts
        if item.get("video_id")
    }

    pending = [
        video for video in videos
        if video.get("video_id")
        and video["video_id"] not in saved_ids
    ]

    print("=" * 55)
    print("SATSANG SEARCH - TRANSCRIPT COLLECTION")
    print("=" * 55)
    print("Videos in index:", len(videos))
    print("Existing transcripts:", len(transcripts))
    print("Videos without saved transcripts:", len(pending))
    print("Target new transcripts:", BATCH_SIZE)

    added = 0
    checked = 0

    for video in pending:
        # Stop after saving the requested number of transcripts.
        if added >= BATCH_SIZE:
            break

        video_id = video["video_id"]
        title = video.get("title", "Untitled video")
        channel = video.get("channel", "Unknown")

        checked += 1

        print("\n" + "-" * 55)
        print(f"Checking video {checked}: {title}")
        print("Channel:", channel)
        print("Video ID:", video_id)

        try:
            segments = get_transcript(video_id)

        except KeyboardInterrupt:
            print("\nStopped by user. Previously saved transcripts remain saved.")
            break

        except Exception as error:
            print(
                "Fetch error:",
                type(error).__name__,
                str(error)[:250]
            )
            time.sleep(REQUEST_DELAY)
            continue

        if not segments:
            print("No transcript returned; moving to the next video.")
            time.sleep(REQUEST_DELAY)
            continue

        # Avoid adding a duplicate if the ID is already present.
        if video_id in saved_ids:
            print("Already saved; skipping duplicate.")
            continue

        record = {
            **video,
            "segments": segments,
            "language_note": "Retrieved transcript"
        }

        transcripts.append(record)
        saved_ids.add(video_id)

        try:
            save_json(
                TRANSCRIPTS_FILE,
                {"transcripts": transcripts}
            )

        except Exception as error:
            # Remove the in-memory addition if saving failed.
            transcripts.pop()
            saved_ids.discard(video_id)

            print(
                "SAVE ERROR:",
                type(error).__name__,
                str(error)[:250]
            )
            print("Stopping so the data can be checked.")
            break

        added += 1

        print("SUCCESS: Transcript saved.")
        print("Segments:", len(segments))
        print("New transcripts this run:", added)
        print("Total saved transcripts:", len(transcripts))

        time.sleep(REQUEST_DELAY)

    print("\n" + "=" * 55)
    print("BATCH FINISHED")
    print("=" * 55)
    print("Videos checked:", checked)
    print("New transcripts saved:", added)
    print("Total transcripts:", len(transcripts))
    print("Data file:", TRANSCRIPTS_FILE)


if __name__ == "__main__":
    main()
