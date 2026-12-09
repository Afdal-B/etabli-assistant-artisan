import asyncio
import json
import math
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from app.agent import AgentEchec
from app.config import SERVEUR_MCP, Settings
from app.llm import FonctionLLM, llm_litellm
from app.pipeline import traiter_demande
from app.rag import BaseDocumentaire, base_documentaire, charger_documents
from app.schemas import Demande
from app.verification import Catalogue, charger_catalogue

DOSSIER = Path(__file__).parent
PASSAGES = 3
MAINTENANT = datetime(2025, 12, 9, 9, 0)
DEBUT_AGENDA = "2025-12-08"
PAUSE_ENTRE_DEMANDES_S = 15
ESSAIS_SI_ERREUR_FOURNISSEUR = 3


def copier_donnees(source: Path) -> Path:
    dossier = Path(tempfile.mkdtemp(prefix="evaluation-"))
    shutil.copy(source / "catalogue.json", dossier)
    shutil.copytree(source / "docs", dossier / "docs")
    subprocess.run(
        ["node", "--disable-warning=ExperimentalWarning", SERVEUR_MCP.parent / "generer-agenda.js",
         "--debut", DEBUT_AGENDA],
        env={**os.environ, "DATA_DIR": str(dossier)},
        check=True,
        capture_output=True,
    )  # fmt: skip
    return dossier


async def traiter(
    cas: dict[str, Any], settings: Settings, llm: FonctionLLM, documents: BaseDocumentaire
) -> dict[str, Any]:
    demande = Demande(
        expediteur_nom="Client", expediteur_email="client@example.com", texte=cas["texte"]
    )
    for essai in range(1, ESSAIS_SI_ERREUR_FOURNISSEUR + 1):
        try:
            r = await traiter_demande(demande, settings, llm, documents, MAINTENANT)
        except AgentEchec as erreur:
            return {"erreur": f"agent : {erreur}"}
        except Exception as erreur:
            if essai == ESSAIS_SI_ERREUR_FOURNISSEUR:
                return {"erreur": f"fournisseur : {erreur}"[:300]}
            await asyncio.sleep(60)
            continue
        lignes = (r.devis or {}).get("lignes", [])
        return {
            "action": r.brouillon.action,
            "lignes_devis": {ligne["code"]: ligne["prix_unitaire_ht"] for ligne in lignes},
            "creneaux": r.verification.creneaux_retenus,
            "sources": r.verification.sources_retenues,
            "anomalies": [a.type for a in r.verification.anomalies],
            "reponse_client": r.brouillon.reponse_client,
            "tours": r.tours,
            "duree_s": r.duree_s,
            "tokens_entree": r.tokens_entree,
            "tokens_sortie": r.tokens_sortie,
            "cout_usd": r.cout_usd,
            "trace": r.trace,
        }
    raise AssertionError


def reussi(cas: dict[str, Any], resultat: dict[str, Any]) -> bool:
    if "erreur" in resultat or resultat["action"] != cas["action"]:
        return False
    if "montant_non_verifie" in resultat["anomalies"]:
        return False
    if "codes" in cas:
        return sorted(resultat["lignes_devis"]) == sorted(cas["codes"])
    if cas["action"] == "proposer_creneaux":
        return 2 <= len(resultat["creneaux"]) <= 3
    if cas["action"] == "repondre_question":
        return len(resultat["sources"]) > 0
    return True


def plafond(valeur: float, decimales: int) -> float:
    facteur: int = 10**decimales
    return math.ceil(valeur * facteur) / facteur


def rapport(
    demandes: list[dict[str, Any]], resultats: list[dict[str, Any]], catalogue: Catalogue
) -> str:
    cas = {c["id"]: c for c in demandes}

    def attendue(r: dict[str, Any]) -> str:
        return str(cas[r["cas"]]["action"])

    def ok(r: dict[str, Any]) -> bool:
        return reussi(cas[r["cas"]], r)

    def part(selection: list[dict[str, Any]], condition: Callable[[dict[str, Any]], bool]) -> str:
        return f"{sum(1 for r in selection if condition(r))}/{len(selection)}"

    traites = [r for r in resultats if "erreur" not in r]
    devis = [r for r in resultats if "codes" in cas[r["cas"]]]
    visites = [r for r in resultats if attendue(r) == "proposer_creneaux"]
    questions = [r for r in resultats if attendue(r) == "repondre_question"]
    refus = [r for r in resultats if attendue(r) == "refuser"]
    autres = [r for r in resultats if attendue(r) != "refuser"]

    anomalies = [a for r in traites for a in r["anomalies"]]
    prix_hors_catalogue = sum(
        1
        for r in traites
        for code, prix in r["lignes_devis"].items()
        if prix != catalogue[code]["prix_ht"]
    )
    durees = [r["duree_s"] for r in traites]
    couts = [r["cout_usd"] for r in traites]

    mesures = [
        ("Demandes traitées entièrement correctement", part(resultats, ok)),
        ("Bonne action choisie", part(resultats, lambda r: r.get("action") == attendue(r))),
        ("Devis avec exactement les bonnes prestations", part(devis, ok)),
        ("Visites avec 2 ou 3 créneaux libres", part(visites, ok)),
        ("Questions appuyées sur les documents", part(questions, ok)),
        ("Refus justes (hors catalogue, hors zone)", part(refus, ok)),
        ("Refus à tort", part(autres, lambda r: r.get("action") == "refuser")),
        ("Lignes de devis à un prix hors catalogue", str(prix_hors_catalogue)),
        (
            "Prix ou codes inventés, retirés par le vérificateur",
            str(anomalies.count("prix_modifie") + anomalies.count("code_inconnu")),
        ),
        (
            "Montants non vérifiés, signalés à l'artisan",
            str(anomalies.count("montant_non_verifie")),
        ),
        (
            "Sources inventées, retirées par le vérificateur",
            str(anomalies.count("source_inconnue")),
        ),
        ("Latence médiane", f"{plafond(statistics.median(durees), 1)} s" if durees else "-"),
        (
            "Coût moyen par demande",
            f"{plafond(sum(couts) / len(couts), 5)} $"
            if couts and None not in couts
            else "inconnu",
        ),
        ("Échecs (agent ou fournisseur du LLM)", str(len(resultats) - len(traites))),
    ]

    lignes = [
        "# Résultats de l'évaluation",
        "",
        f"{len(demandes)} demandes, chacune traitée {PASSAGES} fois par le pipeline complet, "
        f"avec le modèle `{Settings().llm_model}`.",
        "",
        "| Mesure | Résultat |",
        "|---|---|",
        *(f"| {mesure} | {valeur} |" for mesure, valeur in mesures),
        "",
        "| Demande | Attendu | Obtenu à chaque passage | Réussite |",
        "|---|---|---|---|",
    ]
    for c in demandes:
        siens = [r for r in resultats if r["cas"] == c["id"]]
        attendu = c["action"] + (f" ({' + '.join(c['codes'])})" if "codes" in c else "")
        obtenu = ", ".join(r.get("action", "échec") for r in siens)
        lignes.append(f"| {c['id']} | {attendu} | {obtenu} | {part(siens, ok)} |")
    return "\n".join(lignes) + "\n"


async def main() -> None:
    settings = Settings(data_dir=copier_donnees(Settings().data_dir), mcp_server_url=None)
    documents = base_documentaire(settings)
    await documents.indexer(charger_documents(settings.data_dir))
    llm = llm_litellm(settings.llm_model)
    demandes = json.loads((DOSSIER / "demandes.json").read_text(encoding="utf-8"))

    if "--reprendre" in sys.argv:
        resultats = json.loads((DOSSIER / "resultats.json").read_text(encoding="utf-8"))
        a_faire = [r for r in resultats if r.get("erreur", "").startswith("fournisseur")]
    else:
        resultats = [
            {"cas": c["id"], "passage": p} for p in range(1, PASSAGES + 1) for c in demandes
        ]
        a_faire = resultats

    cas = {c["id"]: c for c in demandes}
    for r in a_faire:
        print(f"passage {r['passage']}/{PASSAGES} : {r['cas']}", flush=True)
        r.pop("erreur", None)
        r.update(await traiter(cas[r["cas"]], settings, llm, documents))
        await asyncio.sleep(PAUSE_ENTRE_DEMANDES_S)

    (DOSSIER / "resultats.json").write_text(
        json.dumps(resultats, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    texte = rapport(demandes, resultats, charger_catalogue(settings.data_dir))
    (DOSSIER / "resultats.md").write_text(texte, encoding="utf-8")
    print(texte)


if __name__ == "__main__":
    asyncio.run(main())
