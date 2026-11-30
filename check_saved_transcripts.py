
import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent / "data"

total_files = 0
valid_files = 0
text_found = 0
empty_files = 0

print("Checking saved JSON files locally...")
print("Data folder:", DATA_DIR)
print("-" * 50)

for file_path in DATA_DIR.rglob("*.json"):
    total_files += 1

    try:
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        valid_files += 1

        # Find text in common transcript JSON structures.
        found_text = []

        def scan(obj):
            if isinstance(obj, dict):
                for key, value in obj.items():
                    if key.lower() in ("text", "transcript", "content"):
                        if isinstance(value, str) and value.strip():
                            found_text.append(value.strip())
                    scan(value)
            elif isinstance(obj, list):
                for item in obj:
                    scan(item)

        scan(data)

        if found_text:
            text_found += 1
            print(f"[TEXT FOUND] {file_path.name}")
            print("Sample:", found_text[0][:150])
        else:
            empty_files += 1
            print(f"[NO COMMON TEXT FIELD] {file_path.name}")

    except Exception as error:
        print(f"[INVALID JSON] {file_path.name}: {error}")

print("-" * 50)
print("JSON files found:", total_files)
print("Valid JSON files:", valid_files)
print("Files containing transcript-like text:", text_found)
print("Files without common text fields:", empty_files)
print("Check complete. No YouTube requests were made.")
