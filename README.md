# PodForge 🎙️

Blog-to-Podcast converter powered by Azure Speech Services.

Paste a link to any blog/technical article and get a listenable podcast — stream it in-browser or download as MP3.

## Features

- **Article Extraction** — Automatically extracts clean text from any blog URL
- **Azure TTS** — High-quality neural voices (English + German)
- **Stream & Download** — Listen in-browser or download MP3
- **Caching** — Generated audio is cached in Azure Blob Storage
- **Entra ID Auth** — Secured with Microsoft Entra ID (Azure AD)

## Architecture

```
User Browser ──► Entra ID Auth (MSAL.js)
       │
       └──► FastAPI Backend (Azure App Service)
                │
                ├─ Scrape article (newspaper3k / BeautifulSoup)
                ├─ Text → Speech (Azure Speech SDK)
                ├─ Store audio → Azure Blob Storage
                └─ Return stream/download URL
```

## Tech Stack

| Component | Technology |
|-----------|------------|
| Backend | Python 3.11+ / FastAPI |
| Frontend | Vanilla HTML/CSS/JS |
| TTS | Azure AI Speech Service |
| Storage | Azure Blob Storage |
| Hosting | Azure App Service (Linux) |
| Auth | Microsoft Entra ID + MSAL |

## Quick Start

### Prerequisites

- Python 3.11+
- Azure CLI (`az`) logged in
- Azure subscription

### Local Development

```bash
# Install dependencies
pip install -r requirements.txt

# Set environment variables (copy from .env.example)
cp .env.example .env

# Run locally
uvicorn app.main:app --reload --port 8000
```

### Deploy Azure Infrastructure

```bash
# Login to Azure
az login

# Deploy all resources
cd infra
./deploy.ps1
```

### Deploy Application

```bash
# Deploy to Azure App Service
az webapp up --name podforge-app --resource-group rg-podforge --runtime "PYTHON:3.11"
```

## Environment Variables

| Variable | Description |
|----------|-------------|
| `AZURE_SPEECH_KEY` | Azure Speech Service subscription key |
| `AZURE_SPEECH_REGION` | Azure region (e.g., `westeurope`) |
| `AZURE_STORAGE_CONNECTION_STRING` | Blob Storage connection string |
| `AZURE_CLIENT_ID` | Entra ID app client ID |
| `AZURE_TENANT_ID` | Entra ID tenant ID |

## License

Private — internal use only.
