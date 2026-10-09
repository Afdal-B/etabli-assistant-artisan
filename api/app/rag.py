import re
import unicodedata
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass
from pathlib import Path

import litellm
from qdrant_client import AsyncQdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

from app.config import Settings

COLLECTION = "documents_artisan"

Embedder = Callable[[list[str]], Awaitable[list[list[float]]]]


@dataclass(frozen=True)
class Passage:
    id: str
    section: str
    texte: str


def decouper(nom_fichier: str, contenu: str) -> list[Passage]:
    passages: list[Passage] = []
    titre = parent = section = ""
    lignes: list[str] = []

    def fermer_la_section() -> None:
        texte = "\n".join(lignes).strip()
        if section and texte:
            id = f"{nom_fichier}#{_slug(section)}"
            passages.append(Passage(id, f"{titre} › {section}", texte))
        lignes.clear()

    for ligne in contenu.splitlines():
        if ligne.startswith("# "):
            titre = ligne[2:].strip()
        elif ligne.startswith("## "):
            fermer_la_section()
            parent = section = ligne[3:].strip()
        elif ligne.startswith("### "):
            fermer_la_section()
            section = f"{parent} › {ligne[4:].strip()}"
        else:
            lignes.append(ligne)
    fermer_la_section()
    return passages


def charger_documents(data_dir: Path) -> list[Passage]:
    return [
        passage
        for chemin in sorted((data_dir / "docs").glob("*.md"))
        for passage in decouper(chemin.name, chemin.read_text(encoding="utf-8"))
    ]


def _slug(texte: str) -> str:
    sans_accents = unicodedata.normalize("NFD", texte).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", sans_accents.lower()).strip("-")


class BaseDocumentaire:
    def __init__(self, client: AsyncQdrantClient, embedder: Embedder) -> None:
        self.client = client
        self.embedder = embedder

    async def indexer(self, passages: list[Passage]) -> None:
        vecteurs = await self.embedder([f"{p.section}\n{p.texte}" for p in passages])
        if await self.client.collection_exists(COLLECTION):
            await self.client.delete_collection(COLLECTION)
        await self.client.create_collection(
            COLLECTION, vectors_config=VectorParams(size=len(vecteurs[0]), distance=Distance.COSINE)
        )
        await self.client.upsert(
            COLLECTION,
            points=[
                PointStruct(
                    id=str(uuid.uuid5(uuid.NAMESPACE_URL, p.id)), vector=v, payload=asdict(p)
                )
                for p, v in zip(passages, vecteurs, strict=True)
            ],
        )

    async def chercher(self, question: str, limite: int = 4) -> list[Passage]:
        [vecteur] = await self.embedder([question])
        reponse = await self.client.query_points(COLLECTION, query=vecteur, limit=limite)
        return [Passage(**(point.payload or {})) for point in reponse.points]


def base_documentaire(settings: Settings) -> BaseDocumentaire:

    async def embedder(textes: list[str]) -> list[list[float]]:
        reponse = await litellm.aembedding(
            model=settings.embedding_model, input=textes, num_retries=3
        )
        return [element["embedding"] for element in reponse.data]

    return BaseDocumentaire(AsyncQdrantClient(url=settings.qdrant_url), embedder)
