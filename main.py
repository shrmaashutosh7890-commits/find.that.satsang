import json
import re
import math
import unicodedata
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse, parse_qs
import os
from googleapiclient.discovery import build

# Optional live YouTube search
try:
    from youtubesearchpython import VideosSearch
    print("YouTube search library loaded successfully.")
except Exception as e:
    VideosSearch = None
    print("YouTube search import failed:", repr(e))

from flask import Flask, render_template, request, jsonify

server = Flask(__name__)

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"


# --------------------------------------------------
# CHANNEL NAMES AND ALIASES
# --------------------------------------------------

CHANNEL_GROUPS = {
    "bhajan_marg": {
        "label": "Bhajan Marg",
        "aliases": [
            "bhajan marg", "bhajan maarg", "bhajanmarg",
            "bhajanmaarg", "भजन मार्ग", "भजनमार्ग",
        ],
    },
    "shri_hit_radha_kripa": {
        "label": "Shri Hit Radha Kripa",
        "aliases": [
            "shri hit radha kripa",
            "shree hit radha kripa",
            "sri hit radha kripa",
            "shri hit radhakripa",
            "shree hit radhakripa",
            "shrihit radhakripa",
            "shreehit radhakripa",
            "hit radha kripa",
            "hit radhakripa",
            "hitradhakripa",
            "श्री हित राधा कृपा",
            "श्रीहित राधा कृपा",
            "श्री हित राधाकृपा",
            "श्रीहित राधाकृपा",
            "हित राधा कृपा",
            "हितराधाकृपा",
        ],
    },
    "sadhan_path": {
        "label": "Sadhan Path",
        "aliases": [
            "sadhan path", "saadhan path",
            "sadhan paath", "saadhan paath",
            "sadhanpath", "sadhanpaath",
            "साधन पथ", "साधनपथ",
            "साधना पथ", "साधन पाथ",
        ],
    },
}


CHANNEL_INTENT_WORDS = set("""
in from on at within only just channel channels
search searching find look looking show results result
please plz for exclusively solely and or ya
me mein main mai se par per hi sirf kewal keval bas
kisi aur other another else not outside except
nahi nahin nhi dusre doosre alawa alaawa
dhundho dhundo dhoondo dhoondho dhundhna dhoondhna
dhundh dhoondh khojo khojna khoj
karo kar karna kare karein karen kijiye karke
batao bataiye dikhana dikhao dikhado
kripya plij
ke ka ki ko
में मे मैं से पर ही सिर्फ केवल बस किसी और
नहीं नही दूसरे दूसरी चैनल चैनलों
खोजो खोजना खोज ढूंढो ढूँढो ढूंढना ढूँढना
करो कर करना करें कीजिए बताओ दिखाओ दिखाना
कृपया प्लीज
के का की को
""".split())


GENERAL_COMMAND_WORDS = set("""
in from on at within only channel channels
search searching find look looking show please plz
for mein main mai me hi sirf kewal keval bas
karo kar karke kijiye dhundho dhundo dhoondo dhoondho
khojo khojna kripya plij
में मे मैं ही सिर्फ केवल बस चैनल
करो कर करना करें कीजिए ढूंढो ढूँढो खोजो खोज
कृपया
""".split())


VIDEO_STOPWORDS = set("""
a an the is are was were be been being
of to for from in on at by with and or as
please search find video videos channel channels
me mein main mai ka ki ke ko se par per hai hain
tha thi the hi sirf bas aur kisi nahi nahin nhi
karo kar kijiye dhundho dhundo dhoondo dhoondho
shri shree sri ji
में मे मैं का की के को से पर है हैं था थी थे
ही सिर्फ बस और किसी नहीं नही करो करें चैनल
""".split())


# --------------------------------------------------
# BASIC HELPERS
# --------------------------------------------------

def load_json(filename, default):
    path = DATA_DIR / filename

    if not path.exists():
        return default

    try:
        with path.open("r", encoding="utf-8-sig") as file:
            return json.load(file)
    except (OSError, json.JSONDecodeError) as error:
        print(f"Could not read {filename}: {error}")
        return default


def get_items(data, key):
    if isinstance(data, list):
        return data

    if isinstance(data, dict):
        value = data.get(key, [])
        return value if isinstance(value, list) else []

    return []


def get_value(item, *keys, default=""):
    if not isinstance(item, dict):
        return default

    for key in keys:
        value = item.get(key)

        if value is not None and value != "":
            return value

    return default


def normalize(text):
    """Preserve Devanagari matras while normalizing text."""
    text = unicodedata.normalize("NFC", str(text)).casefold()
    characters = []

    for character in text:
        category = unicodedata.category(character)

        if character.isspace():
            characters.append(" ")
        elif category[0] in {"L", "M", "N"} or character == "_":
            characters.append(character)
        else:
            characters.append(" ")

    return re.sub(r"\s+", " ", "".join(characters)).strip()


def seconds_to_time(seconds):
    try:
        seconds = max(0, int(float(seconds)))
    except (TypeError, ValueError):
        seconds = 0

    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)

    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"

    return f"{minutes}:{secs:02d}"


def get_segments(transcript):
    if not isinstance(transcript, dict):
        return []

    for key in ("segments", "transcript", "captions", "entries"):
        value = transcript.get(key)

        if isinstance(value, list):
            return value

    return []


def get_video_id(item):
    video_id = str(get_value(
        item, "video_id", "videoId", "youtube_id", "id"
    )).strip()

    if video_id:
        return video_id

    url = str(get_value(
        item, "url", "video_url", "youtube_url", "link"
    )).strip()

    try:
        parsed = urlparse(url)

        if parsed.hostname in (
            "youtube.com", "www.youtube.com", "m.youtube.com"
        ):
            return parse_qs(parsed.query).get("v", [""])[0]

        if parsed.hostname == "youtu.be":
            return parsed.path.strip("/").split("/")[0]

    except (ValueError, AttributeError):
        pass

    return ""


def get_channel_id(channel):
    channel_id = str(get_value(
        channel, "channel_id", "channelId", "id"
    )).strip()

    if channel_id:
        return channel_id

    url = str(get_value(channel, "url", "channel_url", "link")).strip()

    try:
        parts = urlparse(url).path.strip("/").split("/")

        if len(parts) >= 2 and parts[0] == "channel":
            return parts[1]
    except (ValueError, AttributeError):
        pass

    return ""


# --------------------------------------------------
# CHANNEL DETECTION
# --------------------------------------------------

def make_alias_pattern(alias):
    words = normalize(alias).split()

    if not words:
        return None

    pattern = r"(?<!\w)" + r"\s+".join(
        re.escape(word) for word in words
    ) + r"(?!\w)"

    return re.compile(pattern, flags=re.UNICODE)


def find_channel_mentions(text):
    normalized_text = normalize(text)
    candidates = []

    for group_key, config in CHANNEL_GROUPS.items():
        for alias in config["aliases"]:
            pattern = make_alias_pattern(alias)

            if pattern is None:
                continue

            for match in pattern.finditer(normalized_text):
                candidates.append({
                    "group": group_key,
                    "start": match.start(),
                    "end": match.end(),
                    "length": match.end() - match.start(),
                })

    # Prefer the longest channel alias if aliases overlap.
    candidates.sort(
        key=lambda item: (-item["length"], item["start"])
    )

    chosen = []

    for candidate in candidates:
        overlaps = any(
            candidate["start"] < other["end"]
            and other["start"] < candidate["end"]
            for other in chosen
        )

        if not overlaps:
            chosen.append(candidate)

    return sorted(chosen, key=lambda item: item["start"])


def channel_group_for_name(channel_name):
    mentions = find_channel_mentions(channel_name)

    return mentions[0]["group"] if mentions else None


def parse_search_query(question):
    normalized_question = normalize(question)
    mentions = find_channel_mentions(normalized_question)

    selected_groups = sorted({
        mention["group"] for mention in mentions
    })

    # No specified channel: search all channels and remove
    # common search-instruction words.
    if not selected_groups:
        words = [
            word for word in normalized_question.split()
            if word not in GENERAL_COMMAND_WORDS
        ]
        return " ".join(words).strip(), []

    # Remove channel-name spans from right to left.
    cleaned = normalized_question

    for mention in sorted(
        mentions,
        key=lambda item: item["start"],
        reverse=True,
    ):
        cleaned = (
            cleaned[:mention["start"]]
            + " "
            + cleaned[mention["end"]:]
        )

    words = [
        word for word in cleaned.split()
        if word not in CHANNEL_INTENT_WORDS
    ]

    return " ".join(words).strip(), selected_groups


def get_channel_label(group_key):
    data = load_json("channels.json", {"channels": []})

    for channel in get_items(data, "channels"):
        if not isinstance(channel, dict):
            continue

        name = str(get_value(
            channel, "name", "title", "channel_name",
            default=""
        )).strip()

        if name and channel_group_for_name(name) == group_key:
            return name

    return CHANNEL_GROUPS[group_key]["label"]


def prepare_channels():
    data = load_json("channels.json", {"channels": []})
    prepared = []

    for channel in get_items(data, "channels"):
        if not isinstance(channel, dict):
            continue

        name = str(get_value(
            channel, "name", "title", "channel_name",
            default="YouTube Channel"
        ))

        url = str(get_value(
            channel, "url", "channel_url", "link"
        )).strip()

        if url.startswith((
            "https://www.youtube.com/",
            "https://youtube.com/",
        )):
            prepared.append({"name": name, "url": url})
        else:
            prepared.append({"name": name, "url": ""})

    return prepared


# --------------------------------------------------
# TRANSCRIPT INDEX
# --------------------------------------------------

@lru_cache(maxsize=1)
def build_search_index():
    print("Building the transcript search index...")

    videos = get_items(
        load_json("videos.json", {"videos": []}), "videos"
    )
    transcripts = get_items(
        load_json("transcripts.json", {"transcripts": []}),
        "transcripts",
    )
    channels = get_items(
        load_json("channels.json", {"channels": []}), "channels"
    )

    video_lookup = {}

    for video in videos:
        if isinstance(video, dict):
            video_id = get_video_id(video)
            if video_id:
                video_lookup[video_id] = video

    channel_lookup = {}

    for channel in channels:
        if not isinstance(channel, dict):
            continue

        channel_id = get_channel_id(channel)
        if channel_id:
            channel_lookup[channel_id] = str(get_value(
                channel, "name", "title", "channel_name",
                default="YouTube Channel"
            ))

    index = []

    for transcript in transcripts:
        if not isinstance(transcript, dict):
            continue

        video_id = get_video_id(transcript)
        video = video_lookup.get(video_id, {})

        title = get_value(
            transcript, "title", "video_title",
            default=get_value(
                video, "title", "video_title", "name",
                default="Satsang Video"
            )
        )

        channel_name = get_value(
            transcript, "channel_name", "channel_title", "channel",
            default=get_value(
                video, "channel_name", "channel_title", "channel",
                default="Satsang"
            )
        )

        channel_id = str(get_value(
            transcript, "channel_id", "channelId",
            default=get_value(video, "channel_id", "channelId")
        )).strip()

        if channel_id in channel_lookup:
            channel_name = channel_lookup[channel_id]

        video_url = (
            f"https://www.youtube.com/watch?v={video_id}"
            if video_id else ""
        )

        thumbnail_url = (
            f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"
            if video_id else ""
        )

        for segment in get_segments(transcript):
            if not isinstance(segment, dict):
                continue

            segment_text = str(get_value(
                segment, "text", "content"
            )).strip()

            if not segment_text:
                continue

            try:
                start = max(0.0, float(get_value(
                    segment, "start", "offset", "timestamp",
                    default=0,
                )))
            except (TypeError, ValueError):
                start = 0.0

            index.append({
                "video_id": video_id,
                "title": str(title),
                "channel": str(channel_name),
                "channel_group": channel_group_for_name(channel_name),
                "video_url": video_url,
                "thumbnail_url": thumbnail_url,
                "text": segment_text,
                "normalized_text": normalize(segment_text),
                "seconds": int(start),
                "time": seconds_to_time(start),
            })

    print(f"Search index ready: {len(index)} transcript segments.")
    return index


def search_transcripts(query, selected_groups):
    terms = normalize(query).split()

    if not terms:
        return []

    grouped = {}

    for item in build_search_index():
        if selected_groups and (
            item.get("channel_group") not in selected_groups
        ):
            continue

        if not all(term in item["normalized_text"] for term in terms):
            continue

        group_key = item["video_id"] or (
            item["title"] + "|" + item["channel"]
        )

        if group_key not in grouped:
            grouped[group_key] = {
                "video_id": item["video_id"],
                "title": item["title"],
                "channel": item["channel"],
                "video_url": item["video_url"],
                "thumbnail_url": item["thumbnail_url"],
                "matches": [],
            }

        duplicate = any(
            match["seconds"] == item["seconds"]
            and match["text"] == item["text"]
            for match in grouped[group_key]["matches"]
        )

        if not duplicate:
            video_id = item["video_id"]

            grouped[group_key]["matches"].append({
                "text": item["text"],
                "seconds": item["seconds"],
                "time": item["time"],
                "timestamp_url": (
                    f"https://www.youtube.com/watch?v={video_id}"
                    f"&t={item['seconds']}s"
                    if video_id else ""
                ),
            })

    results = list(grouped.values())

    for result in results:
        result["matches"].sort(key=lambda match: match["seconds"])

    normalized_query = normalize(query)

    results.sort(
        key=lambda result: (
            0 if any(
                normalized_query in normalize(match["text"])
                for match in result["matches"]
            ) else 1,
            result["title"].casefold(),
        )
    )

    return results


# --------------------------------------------------
# TITLE-BASED VIDEO FALLBACK
# Does NOT fetch transcripts or download video content.
# --------------------------------------------------

def get_video_catalog_record(video):
    video_id = get_video_id(video)

    channel_name = str(get_value(
        video,
        "channel_name", "channel_title", "channel",
        "uploader", "playlist_title",
        default="Satsang",
    )).strip()

    title = str(get_value(
        video, "title", "video_title", "name",
        default="Satsang Video",
    )).strip()

    description = str(get_value(
        video, "description", "summary",
        default="",
    )).strip()

    video_url = str(get_value(
        video, "url", "video_url", "youtube_url", "link",
        default="",
    )).strip()

    if not video_url and video_id:
        video_url = f"https://www.youtube.com/watch?v={video_id}"

    thumbnail_url = str(get_value(
        video, "thumbnail_url", "thumbnail",
        default="",
    )).strip()

    if not thumbnail_url and video_id:
        thumbnail_url = (
            f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"
        )

    return {
        "video_id": video_id,
        "title": title,
        "channel": channel_name,
        "channel_group": channel_group_for_name(channel_name),
        "video_url": video_url,
        "thumbnail_url": thumbnail_url,
        "description": description,
    }


def title_relevance(query, title, description=""):
    """
    Rank a candidate using indexed title and optional description text.

    This is text-based matching, not visual AI analysis of thumbnails.
    """
    query_text = normalize(query)
    title_text = normalize(title)
    description_text = normalize(description)

    query_terms = [
        word for word in query_text.split()
        if word not in VIDEO_STOPWORDS and len(word) > 1
    ]

    if not query_terms:
        return 0.0

    title_words = set(title_text.split())
    description_words = set(description_text.split())

    matched_title = 0
    matched_any = 0
    score = 0.0

    if query_text and query_text in title_text:
        score += 5.0

    elif query_text and query_text in description_text:
        score += 1.5

    for term in query_terms:
        exact_title_match = term in title_words
        partial_title_match = any(
            min(len(term), len(word)) >= 3
            and (term in word or word in term)
            for word in title_words
        )

        fuzzy_title_match = False

        if not exact_title_match and not partial_title_match and term.isascii():
            fuzzy_title_match = any(
                word.isascii()
                and len(word) >= 4
                and SequenceMatcher(None, term, word).ratio() >= 0.84
                for word in title_words
            )

        if exact_title_match:
            score += 3.0
            matched_title += 1
            matched_any += 1

        elif partial_title_match or fuzzy_title_match:
            score += 1.7
            matched_title += 1
            matched_any += 1

        else:
            description_match = (
                term in description_words
                or any(
                    min(len(term), len(word)) >= 3
                    and (term in word or word in term)
                    for word in description_words
                )
            )

            if description_match:
                score += 0.7
                matched_any += 1

    # For longer queries, avoid suggestions based on just one
    # unrelated word. Two or more terms can be required.
    required_matches = (
        1 if len(query_terms) <= 2
        else max(2, math.ceil(len(query_terms) * 0.35))
    )

    if matched_any < required_matches:
        return 0.0

    # Prefer titles matching more of the query.
    score += matched_title * 0.5
    score += matched_any / len(query_terms)

    return score


def search_video_catalog(query, selected_groups, limit=25):
    videos = get_items(
        load_json("videos.json", {"videos": []}),
        "videos",
    )

    candidates = []
    seen_ids = set()

    for video in videos:
        if not isinstance(video, dict):
            continue

        record = get_video_catalog_record(video)
        group_key = record["channel_group"]

        # This fallback is limited to the three configured channels.
        if group_key not in CHANNEL_GROUPS:
            continue

        # Respect an explicit request for one channel.
        if selected_groups and group_key not in selected_groups:
            continue

        if record["video_id"]:
            if record["video_id"] in seen_ids:
                continue
            seen_ids.add(record["video_id"])

        score = title_relevance(
            query,
            record["title"],
            record["description"],
        )

        if score <= 0:
            continue

        candidates.append({
            "score": score,
            "video": {
                "video_id": record["video_id"],
                "title": record["title"],
                "channel": record["channel"],
                "video_url": record["video_url"],
                "thumbnail_url": record["thumbnail_url"],
                "matches": [],
            },
        })

    candidates.sort(
        key=lambda candidate: (
            -candidate["score"],
            candidate["video"]["title"].casefold(),
        )
    )

    return [
        candidate["video"]
        for candidate in candidates[:limit]
    ]

def search_live_youtube(query, selected_groups=None, limit=9):
    """Search videos only from the three approved channels."""

    api_key = os.environ.get("YOUTUBE_API_KEY")

    if not api_key:
        print("ERROR: YOUTUBE_API_KEY environment variable not found.")
        return []

    if not query or not query.strip():
        return []

    allowed_channels = [
        {
            "name": "Bhajan Marg",
            "group": "bhajan_marg",
            "id": "UCEk1jBxAl6fe-_G37G7huQA",
        },
        {
            "name": "Shri Hit Radha Kripa",
            "group": "shri_hit_radha_kripa",
            "id": "UC_fmMgNql89jbFI8TNcq9Vg",
        },
        {
            "name": "Sadhan Path",
            "group": "sadhan_path",
            "id": None,
        },
    ]

    if selected_groups:
        allowed_channels = [
            channel for channel in allowed_channels
            if channel["group"] in selected_groups
        ]

    videos = []
    seen_ids = set()

    try:
        youtube = build(
            "youtube",
            "v3",
            developerKey=api_key,
            cache_discovery=False,
        )

        # Resolve Sadhan Path's channel ID from YouTube.
        for channel in allowed_channels:
            if channel["id"] is not None:
                continue

            response = youtube.search().list(
                part="snippet",
                q="Sadhan Path",
                type="channel",
                maxResults=10,
            ).execute()

            for item in response.get("items", []):
                snippet = item.get("snippet", {})
                title = normalize(snippet.get("title", ""))

                if title == normalize("Sadhan Path"):
                    channel["id"] = item.get("id", {}).get("channelId")
                    break

            if not channel["id"]:
                print("Could not verify the Sadhan Path channel ID.")

        active_channels = [
            channel for channel in allowed_channels
            if channel["id"]
        ]

        for channel in active_channels:
            remaining = limit - len(videos)

            if remaining <= 0:
                break

            response = youtube.search().list(
                part="snippet",
                q=query.strip(),
                type="video",
                channelId=channel["id"],
                maxResults=min(5, remaining),
                order="relevance",
            ).execute()

            for item in response.get("items", []):
                video_id = item.get("id", {}).get("videoId")
                snippet = item.get("snippet", {})

                if not video_id or video_id in seen_ids:
                    continue

                if snippet.get("channelId") != channel["id"]:
                    continue

                seen_ids.add(video_id)

                thumbnails = snippet.get("thumbnails", {})
                thumbnail = (
                    thumbnails.get("high", {}).get("url")
                    or thumbnails.get("medium", {}).get("url")
                    or thumbnails.get("default", {}).get("url", "")
                )

                videos.append({
                    "video_id": video_id,
                    "title": snippet.get("title", "Satsang Video"),
                    "channel": channel["name"],
                    "video_url": (
                        f"https://www.youtube.com/watch?v={video_id}"
                    ),
                    "thumbnail_url": thumbnail,
                    "matches": [],
                })

        return videos[:limit]

    except Exception as error:
        print("YouTube Data API search failed:", repr(error))
        return []

# --------------------------------------------------
# WEBSITE ROUTES
# --------------------------------------------------

@server.route("/")
def home():
    return render_template(
        "index.html",
        channels=prepare_channels()
    )


@server.route("/search", methods=["POST"])
def search():
    data = request.get_json(silent=True) or {}
    question = str(data.get("question", "")).strip()

    if not question:
        return jsonify({
            "results": [],
            "related_youtube_videos": [],
            "total_matches": 0,
            "result_type": "transcripts",
            "message": "Please enter a word or question.",
        })

    cleaned_query, selected_groups = parse_search_query(question)

    channel_labels = [
        get_channel_label(group)
        for group in selected_groups
    ]

    if not cleaned_query:
        return jsonify({
            "results": [],
            "related_youtube_videos": [],
            "total_matches": 0,
            "result_type": "transcripts",
            "channel_filter": channel_labels,
            "message": (
                "Please also enter the word or phrase you want to find."
            ),
        })

    # 1. Search saved transcript segments first.
    transcript_results = search_transcripts(
        cleaned_query, selected_groups
    )

    # 2. Search YouTube regardless of transcript matches.
    # Requires VideosSearch to be imported and installed.
    related_videos = search_live_youtube(
        cleaned_query, selected_groups, limit=8
    )

    # Avoid showing the same video twice.
    transcript_video_ids = {
        str(item.get("video_id", "")).strip()
        for item in transcript_results
        if item.get("video_id")
    }

    related_videos = [
        item for item in related_videos
        if item.get("video_id") not in transcript_video_ids
    ]

    scope = (
        "in " + ", ".join(channel_labels)
        if channel_labels
        else "across all configured channels"
    )

    # 3. If transcripts match, return them first and related videos separately.
    if transcript_results:
        return jsonify({
            "results": transcript_results[:100],
            "related_youtube_videos": related_videos,
            "total_matches": len(transcript_results),
            "result_type": "transcripts",
            "channel_filter": channel_labels,
            "search_query": cleaned_query,
            "youtube_search_available": bool(
    os.environ.get("YOUTUBE_API_KEY")
),
            "message": (
                f"Found {len(transcript_results)} matching videos "
                f"{scope} in saved transcripts. "
                "Related YouTube videos are listed below when available."
            ),
        })

    # 4. No transcript match: search the existing local video catalogue.
    # This reads indexed metadata from videos.json.
    video_results = search_video_catalog(
        cleaned_query, selected_groups
    )

    # Remove duplicates between live YouTube results and local suggestions.
    related_video_ids = {
        str(item.get("video_id", "")).strip()
        for item in related_videos
        if item.get("video_id")
    }

    video_results = [
        item for item in video_results
        if not item.get("video_id")
        or item.get("video_id") not in related_video_ids
    ]

    # Live YouTube results first, followed by local catalogue suggestions.
    combined_results = related_videos + video_results

    if combined_results:
        message = (
            "No saved transcript matched your search. "
            f"Found {len(combined_results)} related video suggestions "
            f"{scope}. Open a video to check its content."
        )
    else:
        message = (
            "No saved transcript or related video was found. "
            "Try another Hindi phrase or refresh the video catalogue."
        )

    return jsonify({
        "results": combined_results,
        "related_youtube_videos": [],
        "total_matches": len(combined_results),
        "result_type": "video_suggestions",
        "channel_filter": channel_labels,
        "search_query": cleaned_query,
        "youtube_search_available": bool(
    os.environ.get("YOUTUBE_API_KEY")
),
        "message": message,
    })


if __name__ == "__main__":
    print("Satsang Search is starting...")
    server.run(debug=False)