from decimal import Decimal
from typing import Any

from app.schemas import Brouillon, LigneProposee
from app.verification import (
    Verification,
    charger_catalogue,
    extraire_montants,
    montants_connus,
    verifier,
)
from tests.conftest import DATA_DIR

CATALOGUE = charger_catalogue(DATA_DIR)
MONTANTS = montants_connus(DATA_DIR, CATALOGUE)
LIBRES = {9, 12, 14}


def verifier_brouillon(passages_vus: set[str] | None = None, **champs: Any) -> Verification:
    valeurs: dict[str, Any] = {
        "action": "preparer_devis",
        "resume": "Fuite sous l'évier",
        "reponse_client": "Bonjour, vous trouverez le devis en pièce jointe.",
    }
    brouillon = Brouillon(**(valeurs | champs))
    return verifier(brouillon, CATALOGUE, LIBRES, MONTANTS, passages_vus or set())


def ligne(code: str, prix: float) -> LigneProposee:
    return LigneProposee(code=code, libelle="…", quantite=1, prix_unitaire_ht=prix)


def types(verification: Verification) -> list[str]:
    return [a.type for a in verification.anomalies]


def test_brouillon_correct_sans_anomalie() -> None:
    v = verifier_brouillon(lignes_devis=[ligne("DEP-Z1", 35), ligne("fui-04", 85.001)])
    assert v.anomalies == []
    assert [ligne.code for ligne in v.lignes_retenues] == ["DEP-Z1", "FUI-04"]
    assert v.lignes_retenues[1].libelle == "Remplacement de siphon d'évier ou de lavabo"


def test_ligne_inventee_retiree() -> None:
    v = verifier_brouillon(lignes_devis=[ligne("FUI-04", 85), ligne("PAC-01", 9000)])
    assert [ligne.code for ligne in v.lignes_retenues] == ["FUI-04"]
    assert types(v) == ["code_inconnu"]


def test_prix_modifie_d_un_centime_retire() -> None:
    v = verifier_brouillon(lignes_devis=[ligne("FUI-04", 85.01)])
    assert v.lignes_retenues == []
    assert types(v) == ["prix_modifie", "devis_vide"]


def test_creneaux_pris_retires() -> None:
    v = verifier_brouillon(action="proposer_creneaux", creneaux_proposes=[9, 10, 14])
    assert v.creneaux_retenus == [9, 14]
    assert types(v) == ["creneau_indisponible"]

    v = verifier_brouillon(action="proposer_creneaux", creneaux_proposes=[1])
    assert types(v) == ["creneau_indisponible", "aucun_creneau"]


def test_montants_de_la_reponse() -> None:
    texte = "Déplacement 35 € HT (38,50 € TTC), acompte dès 500 € TTC, réparation environ 70 €."
    v = verifier_brouillon(action="refuser", reponse_client=texte)
    assert types(v) == ["montant_non_verifie"]
    assert "70" in v.anomalies[0].detail


def test_extraire_montants() -> None:
    assert extraire_montants("35 €, 1 250,50 euros et 59.5€ ; 12 radiateurs") == {
        Decimal("35"),
        Decimal("1250.50"),
        Decimal("59.5"),
    }


def test_sources() -> None:
    vus = {"faq.md#a", "faq.md#b"}
    v = verifier_brouillon(vus, action="repondre_question", sources=["faq.md#a", "faq.md#x"])
    assert v.sources_retenues == ["faq.md#a"]
    assert types(v) == ["source_inconnue"]

    v = verifier_brouillon(vus, action="repondre_question")
    assert types(v) == ["sans_source"]
