import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass
class Settings:
    # Azure Speech
    speech_key: str = os.getenv("AZURE_SPEECH_KEY", "")
    speech_region: str = os.getenv("AZURE_SPEECH_REGION", "westeurope")

    # Azure Blob Storage
    storage_connection_string: str = os.getenv("AZURE_STORAGE_CONNECTION_STRING", "")
    storage_container: str = "podcasts"

    # Entra ID
    client_id: str = os.getenv("AZURE_CLIENT_ID", "")
    tenant_id: str = os.getenv("AZURE_TENANT_ID", "")
    authority: str = ""

    # App
    app_env: str = os.getenv("APP_ENV", "production")
    app_url: str = os.getenv("APP_URL", "http://localhost:8000")

    # TTS voices
    voice_en: str = "en-US-AndrewMultilingualNeural"
    voice_de: str = "de-DE-ConradNeural"

    def __post_init__(self):
        self.authority = f"https://login.microsoftonline.com/{self.tenant_id}"

    @property
    def is_dev(self) -> bool:
        return self.app_env == "development"


settings = Settings()
