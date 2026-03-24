/**
 * PodForge — Main Application Logic
 */

const DOM = {
    form: () => document.getElementById("convert-form"),
    urlInput: () => document.getElementById("url-input"),
    btnConvert: () => document.getElementById("btn-convert"),
    btnText: () => document.querySelector(".btn-text"),
    btnLoading: () => document.querySelector(".btn-loading"),
    progress: () => document.getElementById("progress"),
    progressFill: () => document.getElementById("progress-fill"),
    progressText: () => document.getElementById("progress-text"),
    error: () => document.getElementById("error"),
    errorText: () => document.getElementById("error-text"),
    playerSection: () => document.getElementById("player-section"),
    podcastTitle: () => document.getElementById("podcast-title"),
    podcastLang: () => document.getElementById("podcast-lang"),
    podcastCached: () => document.getElementById("podcast-cached"),
    audioPlayer: () => document.getElementById("audio-player"),
    btnDownload: () => document.getElementById("btn-download"),
};

/**
 * Handle the convert form submission.
 */
async function handleConvert(event) {
    event.preventDefault();
    
    const url = DOM.urlInput().value.trim();
    if (!url) return;

    clearError();
    showLoading(true);
    hidePlayer();

    // Animate progress
    updateProgress(10, "Extracting article...");

    try {
        const progressTimer = simulateProgress();

        const response = await apiCall("/api/convert", {
            method: "POST",
            body: JSON.stringify({ url }),
        });

        clearInterval(progressTimer);

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || `Request failed (${response.status})`);
        }

        updateProgress(100, "Done!");

        const data = await response.json();
        showPlayer(data);
    } catch (err) {
        showError(err.message || "An unexpected error occurred");
    } finally {
        showLoading(false);
    }
}

/**
 * Simulate progress while waiting for the API.
 */
function simulateProgress() {
    let progress = 10;
    const stages = [
        { at: 20, text: "Downloading article..." },
        { at: 35, text: "Parsing content..." },
        { at: 50, text: "Synthesizing speech..." },
        { at: 70, text: "Generating audio..." },
        { at: 85, text: "Uploading podcast..." },
        { at: 92, text: "Almost there..." },
    ];

    return setInterval(() => {
        if (progress < 95) {
            progress += Math.random() * 3;
            progress = Math.min(progress, 95);

            const stage = stages.findLast(s => progress >= s.at);
            if (stage) {
                updateProgress(progress, stage.text);
            }
        }
    }, 800);
}

/**
 * Show the audio player with podcast data.
 */
function showPlayer(data) {
    DOM.podcastTitle().textContent = data.title;
    DOM.podcastLang().textContent = data.language === "de" ? "🇩🇪 German" : "🇺🇸 English";

    if (data.cached) {
        DOM.podcastCached().classList.remove("hidden");
    } else {
        DOM.podcastCached().classList.add("hidden");
    }

    const player = DOM.audioPlayer();
    player.src = data.stream_url;
    player.load();

    DOM.btnDownload().href = data.download_url;
    DOM.btnDownload().download = `${sanitizeFilename(data.title)}.mp3`;

    DOM.playerSection().classList.remove("hidden");

    // Auto-scroll to player
    DOM.playerSection().scrollIntoView({ behavior: "smooth", block: "center" });

    // Auto-play
    player.play().catch(() => {
        // Autoplay blocked by browser, user needs to click play
    });
}

function hidePlayer() {
    DOM.playerSection().classList.add("hidden");
    DOM.audioPlayer().pause();
    DOM.audioPlayer().src = "";
}

function resetPlayer() {
    hidePlayer();
    DOM.urlInput().value = "";
    DOM.urlInput().focus();
    DOM.progress().classList.add("hidden");
}

// --- UI Helpers ---

function showLoading(loading) {
    const btn = DOM.btnConvert();
    const text = DOM.btnText();
    const spinner = DOM.btnLoading();

    btn.disabled = loading;
    DOM.urlInput().disabled = loading;

    if (loading) {
        text.classList.add("hidden");
        spinner.classList.remove("hidden");
        DOM.progress().classList.remove("hidden");
    } else {
        text.classList.remove("hidden");
        spinner.classList.add("hidden");
    }
}

function updateProgress(percent, text) {
    DOM.progressFill().style.width = `${percent}%`;
    if (text) DOM.progressText().textContent = text;
}

function showError(message) {
    DOM.error().classList.remove("hidden");
    DOM.errorText().textContent = message;
    DOM.progress().classList.add("hidden");
}

function clearError() {
    DOM.error().classList.add("hidden");
    DOM.errorText().textContent = "";
}

function sanitizeFilename(name) {
    return name
        .replace(/[^a-zA-Z0-9\s\-_äöüÄÖÜß]/g, "")
        .replace(/\s+/g, "-")
        .substring(0, 100)
        .toLowerCase();
}
