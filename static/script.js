
const form = document.getElementById("search-form");
const input = document.getElementById("question");
const button = document.getElementById("search-button");
const statusBox = document.getElementById("search-status");
const resultsBox = document.getElementById("results");
const relatedSection = document.getElementById("related-youtube-section");
const relatedResultsBox = document.getElementById("related-youtube-results");

function addText(parent, tag, className, text) {
    const element = document.createElement(tag);

    if (className) {
        element.className = className;
    }

    element.textContent = text;
    parent.appendChild(element);

    return element;
}

function makeLink(url, label, className = "") {
    const link = document.createElement("a");

    link.href = url;
    link.textContent = label;

    if (className) {
        link.className = className;
    }

    link.target = "_blank";
    link.rel = "noopener noreferrer";

    return link;
}

function renderVideoCards(container, videos, mode = "transcripts") {
    videos.forEach((video) => {
        const card = document.createElement("article");
        card.className = "result-card";

        if (video.thumbnail_url && video.video_url) {
            const thumbnailLink = makeLink(
                video.video_url,
                "",
                "thumbnail-link"
            );

            const image = document.createElement("img");
            image.className = "thumbnail";
            image.src = video.thumbnail_url;
            image.alt = `${video.title || "Satsang video"} thumbnail`;
            image.loading = "lazy";

            image.addEventListener("error", () => {
                thumbnailLink.remove();
            });

            thumbnailLink.appendChild(image);
            card.appendChild(thumbnailLink);
        }

        addText(
            card,
            "p",
            "channel-name",
            video.channel || "Satsang"
        );

        addText(
            card,
            "h2",
            "video-title",
            video.title || "Satsang Video"
        );

        if (mode === "related") {
            addText(
                card,
                "p",
                "suggestion-note",
                "This YouTube video is related to your search query. Open it to check its relevance."
            );
        } else if (mode === "video_suggestions") {
            addText(
                card,
                "p",
                "suggestion-note",
                "Suggested from YouTube search or the locally indexed video catalogue. Open the video to verify its relevance."
            );
        } else {
            const matches = Array.isArray(video.matches)
                ? video.matches
                : [];

            addText(
                card,
                "p",
                "match-count",
                `${matches.length} matching ${
                    matches.length === 1 ? "segment" : "segments"
                }`
            );

            const matchList = document.createElement("div");
            matchList.className = "match-list";

            matches.forEach((match) => {
                const matchItem = document.createElement("div");
                matchItem.className = "match-item";

                addText(
                    matchItem,
                    "p",
                    "match-text",
                    match.text || ""
                );

                if (match.timestamp_url) {
                    matchItem.appendChild(
                        makeLink(
                            match.timestamp_url,
                            `▶ ${match.time || "Open timestamp"}`,
                            "timestamp-link"
                        )
                    );
                } else {
                    addText(
                        matchItem,
                        "span",
                        "no-link",
                        `Timestamp: ${match.time || "Unavailable"}`
                    );
                }

                matchList.appendChild(matchItem);
            });

            card.appendChild(matchList);
        }

        if (video.video_url) {
            const actions = document.createElement("div");
            actions.className = "video-actions";

            actions.appendChild(
                makeLink(
                    video.video_url,
                    "Watch Full Video ↗",
                    "full-video-link"
                )
            );

            card.appendChild(actions);
        }

        container.appendChild(card);
    });
}

function showResults(
    results,
    emptyMessage = "",
    resultType = "transcripts"
) {
    resultsBox.replaceChildren();

    if (!results.length) {
        addText(
            resultsBox,
            "p",
            "empty-result",
            emptyMessage || "No matching text or related videos were found."
        );
        return;
    }

    if (resultType === "video_suggestions") {
        addText(
            resultsBox,
            "p",
            "suggestion-heading",
            "Related videos — no matching saved transcript was found"
        );
    }

    renderVideoCards(resultsBox, results, resultType);
}

function showRelatedVideos(videos) {
    relatedResultsBox.replaceChildren();

    if (!Array.isArray(videos) || videos.length === 0) {
        relatedSection.hidden = true;
        return;
    }

    relatedSection.hidden = false;
    renderVideoCards(relatedResultsBox, videos, "related");
}

form.addEventListener("submit", async (event) => {
    event.preventDefault();

    const question = input.value.trim();

    if (!question) {
        statusBox.textContent = "Please enter a word or phrase.";
        input.focus();
        return;
    }

    button.disabled = true;
    button.textContent = "Searching...";

    statusBox.textContent =
        "Searching saved transcripts and related YouTube videos...";

    resultsBox.replaceChildren();
    relatedResultsBox.replaceChildren();
    relatedSection.hidden = true;

    try {
        const response = await fetch("/search", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ question })
        });

        if (!response.ok) {
            throw new Error(
                `Request failed with status ${response.status}`
            );
        }

        const data = await response.json();

        const results = Array.isArray(data.results)
            ? data.results
            : [];

        const relatedVideos = Array.isArray(data.related_youtube_videos)
            ? data.related_youtube_videos
            : [];

        showResults(
            results,
            data.message || "",
            data.result_type || "transcripts"
        );

        showRelatedVideos(relatedVideos);

        statusBox.textContent = data.message || "Search complete.";

        if (
            data.total_matches > results.length &&
            data.result_type !== "video_suggestions"
        ) {
            statusBox.textContent +=
                ` Showing the first ${results.length} videos.`;
        }

    } catch (error) {
        console.error("Search error:", error);

        statusBox.textContent =
            "Search failed. Please check that the server is running and try again.";
    } finally {
        button.disabled = false;
        button.textContent = "Search ↗";
    }
});

// Homepage carousel
const slides = Array.from(document.querySelectorAll(".slide"));
const progressBar = document.getElementById("progress-bar");
const previousButton = document.getElementById("prev-slide");
const nextButton = document.getElementById("next-slide");

let currentSlide = 0;

function showSlide(index) {
    if (!slides.length) return;

    currentSlide = (index + slides.length) % slides.length;

    slides.forEach((slide, slideIndex) => {
        slide.classList.toggle(
            "active",
            slideIndex === currentSlide
        );
    });

    if (progressBar) {
        progressBar.style.width =
            `${((currentSlide + 1) / slides.length) * 100}%`;
    }
}

if (previousButton) {
    previousButton.addEventListener("click", () => {
        showSlide(currentSlide - 1);
    });
}

if (nextButton) {
    nextButton.addEventListener("click", () => {
        showSlide(currentSlide + 1);
    });
}

showSlide(0);
