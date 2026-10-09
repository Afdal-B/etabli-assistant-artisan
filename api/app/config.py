from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

RACINE = Path(__file__).resolve().parents[2]
SERVEUR_MCP = RACINE / "mcp-server" / "dist" / "index.js"

load_dotenv(RACINE / ".env")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_ignore_empty=True)

    llm_model: str = "gemini/gemini-3.5-flash-lite"
    embedding_model: str = "gemini/gemini-embedding-2"
    mcp_server_url: str | None = None
    data_dir: Path = RACINE / "data"
    qdrant_url: str = "http://localhost:6333"


def maintenant_local() -> datetime:
    return datetime.now(ZoneInfo("Europe/Paris")).replace(tzinfo=None, second=0, microsecond=0)
