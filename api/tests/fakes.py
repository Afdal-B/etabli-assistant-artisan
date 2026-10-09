import json
import re
import unicodedata
import zlib
from typing import Any

from app.llm import AppelOutil, Message, ReponseLLM


def appel(nom: str, arguments: dict[str, Any], id: str = "a1") -> ReponseLLM:
    return ReponseLLM(
        message={
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {
                    "id": id,
                    "type": "function",
                    "function": {"name": nom, "arguments": json.dumps(arguments)},
                }
            ],
        },
        appels=[AppelOutil(id, nom, arguments)],
        tokens_entree=100,
        tokens_sortie=20,
        cout_usd=0.001,
    )


class FauxLLM:
    def __init__(self, reponses: list[ReponseLLM]) -> None:
        self.reponses = list(reponses)
        self.historiques: list[list[Message]] = []

    async def __call__(self, messages: list[Message], outils: list[dict[str, Any]]) -> ReponseLLM:
        self.historiques.append(list(messages))
        return self.reponses.pop(0)


async def faux_embedder(textes: list[str]) -> list[list[float]]:
    vecteurs = []
    for texte in textes:
        texte = unicodedata.normalize("NFD", texte.lower()).encode("ascii", "ignore").decode()
        vecteur = [0.0] * 256
        for mot in re.findall(r"[a-z]{4,}", texte):
            vecteur[zlib.crc32(mot[:5].encode()) % 256] += 1
        vecteurs.append(vecteur)
    return vecteurs
