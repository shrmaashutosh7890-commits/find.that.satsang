
import json
from pathlib import Path

folder = Path("data")

for filename, key in [
    ("channels.json", "channels"),
    ("videos.json", "videos"),
    ("transcripts.json", "transcripts")
]:
    path = folder / filename

    print("\n" + "=" * 45)
    print("FILE:", filename)

    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        records = data.get(key, [])

        print("Total records:", len(records)
              if isinstance(records, (list, dict))
              else "Unknown")

        if isinstance(records, dict):
            records = list(records.values())

        if isinstance(records, list):
            for i, record in enumerate(records[:2], 1):
                print(f"\nRecord {i}:")
                print(json.dumps(
                    record,
                    ensure_ascii=False,
                    indent=2
                )[:2500])
        else:
            print(json.dumps(
                records,
                ensure_ascii=False,
                indent=2
            )[:2500])

    except Exception as e:
        print("Error:", e)

print("\nLocal inspection finished. No YouTube requests made.")
