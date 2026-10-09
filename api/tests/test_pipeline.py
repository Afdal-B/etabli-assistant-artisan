from datetime import datetime
from typing import Any

import pytest

from app.config import Settings
from app.pipeline import Resultat, traiter_demande
from app.rag import charger_documents
from app.schemas import Demande
from tests.conftest import base_en_memoire, necessite_mcp
from tests.fakes import FauxLLM, appel

pytestmark = [necessite_mcp, pytest.mark.anyio]

DEMANDE = Demande(
    expediteur_nom="Mme Leroy",
    expediteur_email="leroy@example.com",
    texte="Bonjour, le siphon de mon évier fuit. Combien pour le changer ?",
)


def brouillon(action: str, **champs: Any) -> dict[str, Any]:
    return {"action": action, "resume": "…", "reponse_client": "Bonjour. Plomberie Durand"} | champs


async def traiter(
    reglages: Settings, llm: FauxLLM, maintenant: datetime = datetime(2025, 12, 9, 7, 0)
) -> Resultat:
    documents = base_en_memoire()
    await documents.indexer(charger_documents(reglages.data_dir))
    return await traiter_demande(DEMANDE, reglages, llm, documents, maintenant)


async def test_devis_verifie_puis_cree_par_le_serveur_mcp(reglages: Settings) -> None:
    lignes = [
        {"code": "DEP-Z1", "libelle": "Déplacement", "quantite": 1, "prix_unitaire_ht": 35},
        {"code": "FUI-04", "libelle": "Siphon", "quantite": 1, "prix_unitaire_ht": 85},
        {"code": "FUI-05", "libelle": "Flexible", "quantite": 1, "prix_unitaire_ht": 10},
    ]
    llm = FauxLLM(
        [
            appel("chercher_prestations", {"requete": "siphon évier"}),
            appel("rediger_brouillon", brouillon("preparer_devis", lignes_devis=lignes)),
        ]
    )
    resultat = await traiter(reglages, llm)

    assert "FUI-04" in llm.historiques[1][-1]["content"]
    assert [a.type for a in resultat.verification.anomalies] == ["prix_modifie"]
    assert resultat.devis is not None
    assert [ligne["code"] for ligne in resultat.devis["lignes"]] == ["DEP-Z1", "FUI-04"]
    assert resultat.devis["total_ttc"] == 132
    assert (reglages.data_dir / "devis" / f"{resultat.devis['id']}.json").exists()


async def test_creneaux_pris_ou_deja_commences_retires(reglages: Settings) -> None:
    proposition = brouillon("proposer_creneaux", creneaux_proposes=[9, 10, 12])

    resultat = await traiter(reglages, FauxLLM([appel("rediger_brouillon", proposition)]))
    assert resultat.verification.creneaux_retenus == [9, 12]
    assert [c["debut"] for c in resultat.creneaux] == ["2025-12-10T08:00", "2025-12-10T16:00"]

    a_9_heures = datetime(2025, 12, 10, 9, 0)
    resultat = await traiter(
        reglages, FauxLLM([appel("rediger_brouillon", proposition)]), a_9_heures
    )
    assert resultat.verification.creneaux_retenus == [12]


async def test_seules_les_sources_retrouvees_sont_acceptees(reglages: Settings) -> None:
    sources = ["garanties.md#garantie-sur-nos-reparations", "faq.md#inventee"]
    llm = FauxLLM(
        [
            appel("chercher_documents", {"question": "garantie sur une réparation de fuite"}),
            appel("rediger_brouillon", brouillon("repondre_question", sources=sources)),
        ]
    )
    resultat = await traiter(reglages, llm)
    assert [a.detail for a in resultat.verification.anomalies] == [
        "Source faq.md#inventee retirée : introuvable dans les documents"
    ]
