import os
import shutil
import subprocess
from pathlib import Path

import pytest
from qdrant_client import AsyncQdrantClient

from app.config import SERVEUR_MCP, Settings
from app.rag import BaseDocumentaire
from tests.fakes import faux_embedder

DATA_DIR = Settings().data_dir

necessite_mcp = pytest.mark.skipif(
    shutil.which("node") is None or not SERVEUR_MCP.exists(),
    reason="serveur MCP non compilé (npm run build dans mcp-server/)",
)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def reglages(tmp_path: Path) -> Settings:
    shutil.copy(DATA_DIR / "catalogue.json", tmp_path)
    shutil.copytree(DATA_DIR / "docs", tmp_path / "docs")
    generateur = SERVEUR_MCP.parent / "generer-agenda.js"
    subprocess.run(
        ["node", "--disable-warning=ExperimentalWarning", generateur, "--debut", "2025-12-08"],
        env={**os.environ, "DATA_DIR": str(tmp_path)},
        check=True,
        capture_output=True,
    )
    return Settings(data_dir=tmp_path, mcp_server_url=None)


def base_en_memoire() -> BaseDocumentaire:
    return BaseDocumentaire(AsyncQdrantClient(location=":memory:"), faux_embedder)
