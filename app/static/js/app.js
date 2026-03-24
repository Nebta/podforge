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
        loadLibrary();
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

// === Library ===

async function loadLibrary() {
    const list = document.getElementById("library-list");
    list.innerHTML = '<p class="text-muted">Loading...</p>';

    try {
        const response = await apiCall("/api/podcasts");
        if (!response.ok) throw new Error("Failed to load library");

        const data = await response.json();
        const podcasts = data.podcasts;

        if (!podcasts || podcasts.length === 0) {
            list.innerHTML = '<div class="library-empty">No podcasts yet. Convert your first article above!</div>';
            return;
        }

        list.innerHTML = podcasts.map(pod => {
            const date = pod.created_at ? new Date(pod.created_at).toLocaleDateString() : "";
            const size = pod.size_bytes ? `${(pod.size_bytes / 1024 / 1024).toFixed(1)} MB` : "";
            const meta = [date, size].filter(Boolean).join(" · ");

            return `
                <div class="library-item" onclick="playFromLibrary('${escapeAttr(pod.stream_url)}', '${escapeAttr(pod.title)}', '${escapeAttr(pod.download_url)}')">
                    <div class="library-item-info">
                        <div class="library-item-title" title="${escapeAttr(pod.title)}">${escapeHtml(pod.title)}</div>
                        <div class="library-item-meta">${meta}</div>
                    </div>
                    <div class="library-item-actions">
                        <a href="${escapeAttr(pod.download_url)}" class="btn btn-ghost btn-sm" download onclick="event.stopPropagation()">⬇️</a>
                        <button class="btn btn-ghost btn-sm btn-danger" onclick="event.stopPropagation(); deletePodcast('${escapeAttr(pod.podcast_id)}', this)">🗑️</button>
                    </div>
                </div>
            `;
        }).join("");
    } catch (err) {
        list.innerHTML = '<p class="text-muted">Could not load library.</p>';
        console.error("Library error:", err);
    }
}

function playFromLibrary(streamUrl, title, downloadUrl) {
    DOM.podcastTitle().textContent = title;
    DOM.podcastLang().textContent = "";
    DOM.podcastCached().classList.add("hidden");

    const player = DOM.audioPlayer();
    player.src = streamUrl;
    player.load();

    DOM.btnDownload().href = downloadUrl;
    DOM.btnDownload().download = `${sanitizeFilename(title)}.mp3`;

    DOM.playerSection().classList.remove("hidden");
    DOM.playerSection().scrollIntoView({ behavior: "smooth", block: "center" });
    player.play().catch(() => {});
}

async function deletePodcast(podcastId, btn) {
    if (!confirm("Delete this podcast?")) return;

    const item = btn.closest(".library-item");
    item.style.opacity = "0.4";

    try {
        const response = await apiCall(`/api/podcast/${podcastId}`, { method: "DELETE" });
        if (!response.ok) throw new Error("Delete failed");
        item.remove();

        // Show empty state if no items left
        const list = document.getElementById("library-list");
        if (!list.querySelector(".library-item")) {
            list.innerHTML = '<div class="library-empty">No podcasts yet. Convert your first article above!</div>';
        }
    } catch (err) {
        item.style.opacity = "1";
        console.error("Delete error:", err);
    }
}

function escapeHtml(str) {
    const div = document.createElement("div");
    div.textContent = str;
    return div.innerHTML;
}

function escapeAttr(str) {
    return str.replace(/'/g, "&#39;").replace(/"/g, "&quot;");
}

// Load library on app init
document.addEventListener("DOMContentLoaded", () => {
    // Small delay to let auth complete first
    setTimeout(() => {
        if (!document.getElementById("app").classList.contains("hidden")) {
            loadLibrary();
        }
    }, 1500);
});
