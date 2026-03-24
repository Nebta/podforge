"""PodForge — FastAPI application entry point."""

import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, HttpUrl

from app.auth import get_current_user
from app.config import settings
from app.services.extractor import ArticleExtractor
from app.services.storage import BlobStorageService
from app.services.tts import TTSService

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# Service instances
extractor = ArticleExtractor()
tts_service: TTSService | None = None
storage_service: BlobStorageService | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize services on startup."""
    global tts_service, storage_service

    logger.info("Starting PodForge...")

    if settings.speech_key:
        tts_service = TTSService()
        logger.info("TTS service initialized")
    else:
        logger.warning("AZURE_SPEECH_KEY not set — TTS disabled")

    if settings.storage_connection_string:
        storage_service = BlobStorageService()
        logger.info("Blob Storage service initialized")
    else:
        logger.warning("AZURE_STORAGE_CONNECTION_STRING not set — Storage disabled")

    yield

    logger.info("PodForge shutting down")


app = FastAPI(
    title="PodForge",
    description="Blog-to-Podcast converter powered by Azure Speech Services",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS for local development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8000", settings.app_url],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static files and templates
app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")


# --- Request/Response Models ---


class ConvertRequest(BaseModel):
    url: HttpUrl


class ConvertResponse(BaseModel):
    podcast_id: str
    title: str
    language: str
    stream_url: str
    download_url: str
    cached: bool


class PodcastInfo(BaseModel):
    podcast_id: str
    title: str
    source_url: str
    stream_url: str
    download_url: str
    size_bytes: int


class HealthResponse(BaseModel):
    status: str
    tts_available: bool
    storage_available: bool


# --- Routes ---


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """Serve the main page."""
    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "client_id": settings.client_id,
            "tenant_id": settings.tenant_id,
            "app_url": settings.app_url,
        },
    )


@app.get("/health", response_model=HealthResponse)
async def health():
    """Health check endpoint."""
    return HealthResponse(
        status="ok",
        tts_available=tts_service is not None,
        storage_available=storage_service is not None,
    )


@app.post("/api/convert", response_model=ConvertResponse)
async def convert_article(
    body: ConvertRequest,
    user: dict = Depends(get_current_user),
):
    """Convert a blog article URL into a podcast.

    1. Extract article text from the URL
    2. Check if podcast already exists in cache
    3. If not, synthesize speech and upload to blob storage
    4. Return streaming and download URLs
    """
    if not tts_service or not storage_service:
        raise HTTPException(
            status_code=503,
            detail="TTS or Storage service not configured. Check environment variables.",
        )

    url_str = str(body.url)

    # Extract article
    try:
        article = extractor.extract(url_str)
    except Exception as e:
        logger.error(f"Failed to extract article from {url_str}: {e}")
        raise HTTPException(
            status_code=422,
            detail=f"Could not extract article from URL: {str(e)}",
        )

    if not article.text or len(article.text.strip()) < 50:
        raise HTTPException(
            status_code=422,
            detail="Could not extract enough text from the article.",
        )

    # Check cache
    blob_name = storage_service.generate_blob_name(url_str)
    cached = storage_service.exists(blob_name)

    if not cached:
        # Synthesize speech
        try:
            audio_data = tts_service.synthesize(article.text, article.language)
        except Exception as e:
            logger.error(f"TTS synthesis failed: {e}")
            raise HTTPException(
                status_code=500,
                detail=f"Speech synthesis failed: {str(e)}",
            )

        # Upload to storage
        try:
            storage_service.upload(blob_name, audio_data, article.title, url_str)
        except Exception as e:
            logger.error(f"Upload failed: {e}")
            raise HTTPException(
                status_code=500,
                detail=f"Failed to store podcast: {str(e)}",
            )

    # Generate URLs
    stream_url = storage_service.get_stream_url(blob_name)
    download_url = storage_service.get_download_url(blob_name)

    return ConvertResponse(
        podcast_id=blob_name.replace(".mp3", ""),
        title=article.title,
        language=article.language,
        stream_url=stream_url,
        download_url=download_url,
        cached=cached,
    )


@app.get("/api/podcast/{podcast_id}")
async def get_podcast(
    podcast_id: str,
    user: dict = Depends(get_current_user),
):
    """Get podcast metadata and fresh URLs."""
    if not storage_service:
        raise HTTPException(status_code=503, detail="Storage service not configured")

    blob_name = f"{podcast_id}.mp3"

    if not storage_service.exists(blob_name):
        raise HTTPException(status_code=404, detail="Podcast not found")

    metadata = storage_service.get_metadata(blob_name)
    stream_url = storage_service.get_stream_url(blob_name)
    download_url = storage_service.get_download_url(blob_name)

    return PodcastInfo(
        podcast_id=podcast_id,
        title=metadata.get("title", "Untitled"),
        source_url=metadata.get("source_url", ""),
        stream_url=stream_url,
        download_url=download_url,
        size_bytes=metadata.get("size_bytes", 0),
    )


@app.delete("/api/podcast/{podcast_id}")
async def delete_podcast(
    podcast_id: str,
    user: dict = Depends(get_current_user),
):
    """Delete a podcast from storage."""
    if not storage_service:
        raise HTTPException(status_code=503, detail="Storage service not configured")

    blob_name = f"{podcast_id}.mp3"

    if not storage_service.exists(blob_name):
        raise HTTPException(status_code=404, detail="Podcast not found")

    storage_service.delete(blob_name)
    return {"deleted": True, "podcast_id": podcast_id}


@app.get("/api/podcasts")
async def list_podcasts(
    user: dict = Depends(get_current_user),
):
    """List all previously generated podcasts."""
    if not storage_service:
        raise HTTPException(status_code=503, detail="Storage service not configured")

    podcasts = storage_service.list_all()

    # Add fresh stream/download URLs
    for pod in podcasts:
        pod["stream_url"] = storage_service.get_stream_url(pod["blob_name"])
        pod["download_url"] = storage_service.get_download_url(pod["blob_name"])
        del pod["blob_name"]

    return {"podcasts": podcasts}


@app.get("/api/config")
async def get_config():
    """Return public configuration for the frontend (auth settings)."""
    return {
        "client_id": settings.client_id,
        "tenant_id": settings.tenant_id,
        "authority": settings.authority,
        "redirect_uri": settings.app_url + "/",
        "is_dev": settings.is_dev,
    }
