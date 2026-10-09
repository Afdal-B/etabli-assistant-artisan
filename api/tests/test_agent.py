from datetime import date, datetime
from typing import Any

import pytest

from app.agent import (
    MAX_TOURS,
    AgentEchec,
    date_en_toutes_lettres,
    rediger_brouillon,
)
from app.schemas import Demande
from tests.fakes import FauxLLM, appel

DEMANDE = Demande(
    expediteur_nom="Mme Leroy",
    expediteur_email="leroy@example.com",
    objet="Fuite",
    texte="Fuite sous l'évier, vous pouvez passer cette semaine ?",
)
MAINTENANT = datetime(2025, 12, 9, 9, 5)
BROUILLON = {
    "action": "proposer_creneaux",
    "resume": "Fuite sous l'évier",
    "reponse_client": "Bonjour, je peux passer mercredi 9 à 8 h. Plomberie Durand",
    "creneaux_proposes": [9, 12],
}


class FauxOutils:
    def __init__(self) -> None:
        self.appels: list[tuple[str, dict[str, Any]]] = []

    async def definitions(self) -> list[dict[str, Any]]:
        return [{"type": "function", "function": {"name": "creneaux_libres", "parameters": {}}}]

    async def appeler(self, nom: str, arguments: dict[str, Any]) -> str:
        self.appels.append((nom, arguments))
        return '[{"id": 9}, {"id": 12}]'


@pytest.mark.anyio
async def test_appelle_un_outil_puis_redige_le_brouillon() -> None:
    outils = FauxOutils()
    llm = FauxLLM(
        [
            appel("creneaux_libres", {"du": "2025-12-09", "au": "2025-12-13"}),
            appel("rediger_brouillon", BROUILLON, id="a2"),
        ]
    )
    resultat = await rediger_brouillon(DEMANDE, outils, llm, MAINTENANT)

    assert resultat.brouillon.action == "proposer_creneaux"
    assert resultat.brouillon.creneaux_proposes == [9, 12]
    assert resultat.tours == 2
    assert outils.appels == [("creneaux_libres", {"du": "2025-12-09", "au": "2025-12-13"})]
    assert resultat.tokens_entree == 200
    assert resultat.cout_usd == 0.002
    dernier_message = llm.historiques[1][-1]
    assert dernier_message["role"] == "tool"
    assert dernier_message["content"] == '[{"id": 9}, {"id": 12}]'


@pytest.mark.anyio
async def test_la_date_du_jour_est_dans_les_consignes() -> None:
    llm = FauxLLM([appel("rediger_brouillon", BROUILLON)])
    await rediger_brouillon(DEMANDE, FauxOutils(), llm, MAINTENANT)
    assert "mardi 9 décembre 2025, il est 9 h 05" in llm.historiques[0][0]["content"]


@pytest.mark.anyio
async def test_brouillon_invalide_renvoye_au_llm_pour_correction() -> None:
    invalide = BROUILLON | {"action": "offrir_une_remise"}
    llm = FauxLLM([appel("rediger_brouillon", invalide), appel("rediger_brouillon", BROUILLON)])
    resultat = await rediger_brouillon(DEMANDE, FauxOutils(), llm, MAINTENANT)
    assert resultat.tours == 2
    erreur = llm.historiques[1][-1]
    assert erreur["role"] == "tool"
    assert "brouillon invalide" in erreur["content"]


@pytest.mark.anyio
async def test_echec_apres_le_nombre_maximal_de_tours() -> None:
    llm = FauxLLM([appel("creneaux_libres", {}) for _ in range(MAX_TOURS)])
    with pytest.raises(AgentEchec):
        await rediger_brouillon(DEMANDE, FauxOutils(), llm, MAINTENANT)


def test_date_en_toutes_lettres() -> None:
    assert date_en_toutes_lettres(date(2026, 1, 2)) == "vendredi 2 janvier 2026"
