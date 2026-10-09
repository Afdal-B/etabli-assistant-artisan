import json
import re
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from app.schemas import Brouillon, LigneProposee

Catalogue = dict[str, dict[str, Any]]


class Anomalie(BaseModel):
    type: str
    detail: str


class Verification(BaseModel):
    lignes_retenues: list[LigneProposee]
    creneaux_retenus: list[int]
    sources_retenues: list[str]
    anomalies: list[Anomalie]


def charger_catalogue(data_dir: Path) -> Catalogue:
    contenu = json.loads((data_dir / "catalogue.json").read_text(encoding="utf-8"))
    return {p["code"]: p for p in contenu["prestations"]}


MONTANT = re.compile(r"(\d{1,3}(?:[  ]\d{3})*(?:[.,]\d{1,2})?)\s*(?:€|euros?\b)", re.I)


def extraire_montants(texte: str) -> set[Decimal]:
    return {
        Decimal(m.replace(" ", "").replace(" ", "").replace(",", "."))
        for m in MONTANT.findall(texte)
    }


def montants_connus(data_dir: Path, catalogue: Catalogue) -> set[Decimal]:
    montants: set[Decimal] = set()
    for p in catalogue.values():
        ht = Decimal(str(p["prix_ht"]))
        montants |= {ht, _au_centime(ht * (100 + p["tva"]) / 100)}
    for document in (data_dir / "docs").glob("*.md"):
        montants |= extraire_montants(document.read_text(encoding="utf-8"))
    return montants


def verifier(
    brouillon: Brouillon,
    catalogue: Catalogue,
    creneaux_libres: set[int],
    montants_autorises: set[Decimal],
    passages_vus: set[str],
) -> Verification:
    anomalies: list[Anomalie] = []

    def signaler(type: str, detail: str) -> None:
        anomalies.append(Anomalie(type=type, detail=detail))

    lignes: list[LigneProposee] = []
    for ligne in brouillon.lignes_devis:
        code = ligne.code.strip().upper()
        prestation = catalogue.get(code)
        if prestation is None:
            signaler("code_inconnu", f"{ligne.code} « {ligne.libelle} » retiré")
            continue
        prix_catalogue = Decimal(str(prestation["prix_ht"]))
        if _au_centime(Decimal(str(ligne.prix_unitaire_ht))) != prix_catalogue:
            signaler(
                "prix_modifie",
                f"{code} retiré : {ligne.prix_unitaire_ht} € HT proposé, "
                f"{prix_catalogue} € HT au catalogue",
            )
            continue
        lignes.append(ligne.model_copy(update={"code": code, "libelle": prestation["libelle"]}))
    if brouillon.action == "preparer_devis" and not lignes:
        signaler("devis_vide", "Aucune ligne valide : pas de devis")

    creneaux = [c for c in brouillon.creneaux_proposes if c in creneaux_libres]
    for c in brouillon.creneaux_proposes:
        if c not in creneaux_libres:
            signaler("creneau_indisponible", f"Créneau {c} retiré")
    if brouillon.action == "proposer_creneaux" and not creneaux:
        signaler("aucun_creneau", "Aucun créneau libre retenu")

    sources = [s for s in brouillon.sources if s in passages_vus]
    for source in brouillon.sources:
        if source not in passages_vus:
            signaler("source_inconnue", f"Source {source} retirée : introuvable dans les documents")
    if brouillon.action == "repondre_question" and not sources:
        signaler("sans_source", "Réponse sans passage des documents pour l'étayer")

    for montant in sorted(extraire_montants(brouillon.reponse_client) - montants_autorises):
        signaler("montant_non_verifie", f"{montant} € cité dans la réponse : montant inconnu")

    return Verification(
        lignes_retenues=lignes,
        creneaux_retenus=creneaux,
        sources_retenues=sources,
        anomalies=anomalies,
    )


def _au_centime(montant: Decimal) -> Decimal:
    return montant.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
