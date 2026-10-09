import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

import litellm

Message = dict[str, Any]


@dataclass
class AppelOutil:
    id: str
    nom: str
    arguments: dict[str, Any] | None


@dataclass
class ReponseLLM:
    message: Message
    appels: list[AppelOutil]
    tokens_entree: int = 0
    tokens_sortie: int = 0
    cout_usd: float | None = None


FonctionLLM = Callable[[list[Message], list[dict[str, Any]]], Awaitable[ReponseLLM]]


def outil(nom: str, description: str, parametres: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {"name": nom, "description": description, "parameters": parametres},
    }


def llm_litellm(modele: str) -> FonctionLLM:
    async def appeler(messages: list[Message], outils: list[dict[str, Any]]) -> ReponseLLM:
        reponse: Any = await litellm.acompletion(
            model=modele,
            messages=messages,
            tools=outils,
            tool_choice="required",
            drop_params=True,
            num_retries=3,
        )
        message = reponse.choices[0].message
        appels = message.tool_calls or []
        try:
            cout: float | None = litellm.completion_cost(completion_response=reponse)
        except Exception:
            cout = None
        return ReponseLLM(
            message={
                "role": "assistant",
                "content": message.content or "",
                "tool_calls": [
                    {
                        "id": a.id,
                        "type": "function",
                        "function": {"name": a.function.name, "arguments": a.function.arguments},
                    }
                    for a in appels
                ],
            },
            appels=[AppelOutil(a.id, a.function.name, _json(a.function.arguments)) for a in appels],
            tokens_entree=reponse.usage.prompt_tokens,
            tokens_sortie=reponse.usage.completion_tokens,
            cout_usd=cout,
        )

    return appeler


def _json(texte: str | None) -> dict[str, Any] | None:
    try:
        valeur = json.loads(texte or "{}")
    except json.JSONDecodeError:
        return None
    return valeur if isinstance(valeur, dict) else None
