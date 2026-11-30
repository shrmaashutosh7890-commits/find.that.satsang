
import json
from pathlib import Path
from youtube_transcript_api import YouTubeTranscriptApi

base = Path(__file__).resolve().parent
path = base / "data" / "videos.json"

with open(path, "r", encoding="utf-8") as f:
    data = json.load(f)

videos = data.get("videos", [])

if not videos:
    print("No videos found in videos.json")
else:
    video = videos[0]
    video_id = video["video_id"]

    print("Testing video:", video.get("title"))
    print("Video ID:", video_id)

    try:
        api = YouTubeTranscriptApi()
        transcript = api.fetch(
            video_id,
            languages=["hi", "en", "hi-IN", "en-IN"]
        )

        segments = list(transcript)
        print("SUCCESS! Transcript segments:", len(segments))

        for segment in segments[:3]:
            print(segment.text)

    except Exception as error:
        print("ACTUAL ERROR:", type(error).__name__)
        print(str(error))
