
import json
from pathlib import Path

folder = Path("data")

with open(folder / "videos.json", encoding="utf-8") as f:
    videos_data = json.load(f)

with open(folder / "transcripts.json", encoding="utf-8") as f:
    transcripts_data = json.load(f)

videos = videos_data.get("videos", [])
transcripts = transcripts_data.get("transcripts", [])

print("Videos:", len(videos))
print("Transcript records:", len(transcripts))

if videos:
    print("\nFirst video record:")
    print(json.dumps(videos[0], ensure_ascii=False, indent=2)[:1500])

if transcripts:
    print("\nFirst transcript record:")
    print(json.dumps(transcripts[0], ensure_ascii=False, indent=2)[:1500])

query = input("\nSearch a Hindi word: ").strip().casefold()
matches = 0

for record in transcripts:
    if not isinstance(record, dict):
        continue

    segments = record.get("segments", [])

    if isinstance(segments, list):
        for segment in segments:
            if isinstance(segment, dict):
                text = str(segment.get("text", ""))

                if query and query in text.casefold():
                    print("\nMatch:", text)
                    print("Timestamp:", segment.get("start", 0), "seconds")
                    matches += 1
                    if matches >= 10:
                        break

    if matches >= 10:
        break

print("\nMatches shown:", matches)
print("Local test complete. No YouTube requests made.")
