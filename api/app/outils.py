import json
import os
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dataclasses import asdict
from typing import Any

from mcp import Client, StdioServerParameters
from mcp.types import TextContent

from app.config import SERVEUR_MCP, Settings
from app.llm import outil
from app.rag import BaseDocumentaire

OUTILS_MCP_DE_L_AGENT = {"chercher_prestations", "obtenir_prix", "creneaux_libres"}

CHERCHER_DOCUMENTS = outil(
    "chercher_documents",
    "Recherche dans les documents de l'artisan (conditions générales, FAQ, zone "
    "d'intervention et communes, garanties, horaires, paiement). Renvoie les passages les "
    "plus proches de la question, chacun avec son id à citer dans sources.",
    {"type": "object", "properties": {"question": {"type": "string"}}, "required": ["question"]},
)


@asynccontextmanager
async def connexion_mcp(settings: Settings) -> AsyncGenerator[Client, None]:
    cible = settings.mcp_server_url or StdioServerParameters(
        command="node",
        args=["--disable-warning=ExperimentalWarning", str(SERVEUR_MCP), "--stdio"],
        env={"PATH": os.environ.get("PATH", ""), "DATA_DIR": str(settings.data_dir)},
    )
    try:
        async with Client(cible) as client:
            yield client
    except BaseExceptionGroup as groupe:
        exceptions = groupe.exceptions
        while len(exceptions) == 1 and isinstance(exceptions[0], BaseExceptionGroup):
            exceptions = exceptions[0].exceptions
        if len(exceptions) == 1:
            raise exceptions[0] from None
        raise


async def appeler_mcp(client: Client, nom: str, arguments: dict[str, Any]) -> Any:
    resultat = await client.call_tool(nom, arguments)
    texte = _texte(resultat.content)
    if resultat.is_error:
        raise RuntimeError(f"{nom} a échoué : {texte}")
    return json.loads(texte)


class OutilsAgent:
    def __init__(self, client: Client, documents: BaseDocumentaire) -> None:
        self.client = client
        self.documents = documents
        self.passages_vus: set[str] = set()

    async def definitions(self) -> list[dict[str, Any]]:
        outils = []
        for o in (await self.client.list_tools()).tools:
            if o.name in OUTILS_MCP_DE_L_AGENT:
                parametres = {k: v for k, v in o.input_schema.items() if k != "$schema"}
                outils.append(outil(o.name, o.description or "", parametres))
        return [*outils, CHERCHER_DOCUMENTS]

    async def appeler(self, nom: str, arguments: dict[str, Any]) -> str:
        if nom == "chercher_documents":
            return await self.chercher_documents(str(arguments.get("question", "")))
        if nom not in OUTILS_MCP_DE_L_AGENT:
            return f"ERREUR : l'outil {nom} n'est pas disponible."
        resultat = await self.client.call_tool(nom, arguments)
        texte = _texte(resultat.content)
        return f"ERREUR : {texte}" if resultat.is_error else texte

    async def chercher_documents(self, question: str) -> str:
        passages = await self.documents.chercher(question)
        self.passages_vus.update(p.id for p in passages)
        return json.dumps([asdict(p) for p in passages], ensure_ascii=False)


def _texte(contenu: list[Any]) -> str:
    return "\n".join(c.text for c in contenu if isinstance(c, TextContent))
