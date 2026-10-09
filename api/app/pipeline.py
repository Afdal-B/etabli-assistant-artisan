import time
from datetime import datetime, timedelta
from typing import Any

from mcp import Client
from pydantic import BaseModel

from app.agent import rediger_brouillon
from app.config import Settings
from app.llm import FonctionLLM
from app.outils import OutilsAgent, appeler_mcp, connexion_mcp
from app.rag import BaseDocumentaire
from app.schemas import Brouillon, Demande
from app.verification import Verification, charger_catalogue, montants_connus, verifier


class Resultat(BaseModel):
    brouillon: Brouillon
    verification: Verification
    devis: dict[str, Any] | None
    creneaux: list[dict[str, Any]]
    tours: int
    trace: list[str]
    tokens_entree: int
    tokens_sortie: int
    cout_usd: float | None
    duree_s: float


async def traiter_demande(
    demande: Demande,
    settings: Settings,
    llm: FonctionLLM,
    documents: BaseDocumentaire,
    maintenant: datetime,
) -> Resultat:
    debut = time.perf_counter()
    catalogue = charger_catalogue(settings.data_dir)

    async with connexion_mcp(settings) as client:
        outils = OutilsAgent(client, documents)
        agent = await rediger_brouillon(demande, outils, llm, maintenant)

        libres = await creneaux_reservables(client, maintenant)
        verification = verifier(
            agent.brouillon,
            catalogue,
            set(libres),
            montants_connus(settings.data_dir, catalogue),
            outils.passages_vus,
        )

        devis = None
        if agent.brouillon.action == "preparer_devis" and verification.lignes_retenues:
            client_devis = {"nom": demande.expediteur_nom, "email": demande.expediteur_email}
            lignes = [
                {"code": ligne.code, "quantite": ligne.quantite}
                for ligne in verification.lignes_retenues
            ]
            devis = await appeler_mcp(
                client, "creer_devis", {"client": client_devis, "lignes": lignes}
            )

    return Resultat(
        brouillon=agent.brouillon,
        verification=verification,
        devis=devis,
        creneaux=[libres[id] for id in verification.creneaux_retenus],
        tours=agent.tours,
        trace=agent.trace,
        tokens_entree=agent.tokens_entree,
        tokens_sortie=agent.tokens_sortie,
        cout_usd=agent.cout_usd,
        duree_s=round(time.perf_counter() - debut, 2),
    )


async def creneaux_reservables(client: Client, maintenant: datetime) -> dict[int, Any]:
    libres = await appeler_mcp(
        client,
        "creneaux_libres",
        {
            "du": maintenant.date().isoformat(),
            "au": (maintenant + timedelta(days=28)).date().isoformat(),
        },
    )
    apres = maintenant.isoformat(timespec="minutes")
    return {c["id"]: c for c in libres if c["debut"] > apres}
