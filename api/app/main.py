from collections.abc import AsyncGenerator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from app.agent import AgentEchec
from app.config import Settings, maintenant_local
from app.llm import FonctionLLM, llm_litellm
from app.outils import appeler_mcp, connexion_mcp
from app.pipeline import creneaux_reservables, traiter_demande
from app.rag import BaseDocumentaire, base_documentaire, charger_documents
from app.registre import BrouillonEnregistre, RegistreBrouillons
from app.schemas import Demande


@dataclass
class Contexte:
    settings: Settings
    registre: RegistreBrouillons
    documents: BaseDocumentaire
    llm: FonctionLLM
    maintenant: Callable[[], datetime]


def contexte_reel() -> Contexte:
    settings = Settings()
    return Contexte(
        settings=settings,
        registre=RegistreBrouillons(settings.data_dir / "brouillons.sqlite"),
        documents=base_documentaire(settings),
        llm=llm_litellm(settings.llm_model),
        maintenant=maintenant_local,
    )


def creer_app(contexte: Contexte | None = None) -> FastAPI:
    c = contexte or contexte_reel()

    @asynccontextmanager
    async def demarrage(_: FastAPI) -> AsyncGenerator[None, None]:
        await c.documents.indexer(charger_documents(c.settings.data_dir))
        yield

    app = FastAPI(title="Assistant de Plomberie Durand", lifespan=demarrage)

    def trouver(id: str) -> BrouillonEnregistre:
        brouillon = c.registre.lire(id)
        if brouillon is None:
            raise HTTPException(404, f"Brouillon {id} introuvable")
        return brouillon

    def en_attente(id: str) -> BrouillonEnregistre:
        brouillon = trouver(id)
        if brouillon.statut != "en_attente":
            raise HTTPException(409, f"Brouillon déjà traité (statut : {brouillon.statut})")
        return brouillon

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/demandes", status_code=201)
    async def creer_demande(demande: Demande) -> BrouillonEnregistre:
        try:
            resultat = await traiter_demande(
                demande, c.settings, c.llm, c.documents, c.maintenant()
            )
        except AgentEchec as erreur:
            raise HTTPException(502, f"L'agent n'a pas produit de brouillon : {erreur}") from None
        return c.registre.creer(demande, resultat)

    @app.get("/brouillons/{id}")
    def lire_brouillon(id: str) -> BrouillonEnregistre:
        return trouver(id)

    @app.get("/brouillons/{id}/devis.pdf")
    def devis_pdf(id: str) -> FileResponse:
        chemin = (trouver(id).resultat.devis or {}).get("chemin_pdf")
        if not chemin or not Path(chemin).is_file():
            raise HTTPException(404, "Pas de PDF pour ce brouillon")
        return FileResponse(chemin, media_type="application/pdf", filename=Path(chemin).name)

    @app.post("/brouillons/{id}/valider")
    async def valider(id: str) -> BrouillonEnregistre:
        brouillon = en_attente(id)
        creneaux = brouillon.resultat.verification.creneaux_retenus
        demande = brouillon.demande

        async with connexion_mcp(c.settings) as mcp:
            if creneaux:
                pris = set(creneaux) - set(await creneaux_reservables(mcp, c.maintenant()))
                if pris:
                    raise HTTPException(409, f"Créneaux {sorted(pris)} plus disponibles")

            brouillon.statut = "valide"
            if not c.registre.decider(brouillon):
                raise HTTPException(409, "Brouillon déjà traité")

            option = f"{demande.expediteur_nom} <{demande.expediteur_email}> (option)"
            for creneau in creneaux:
                try:
                    await appeler_mcp(mcp, "reserver_creneau", {"id": creneau, "client": option})
                    brouillon.creneaux_reserves.append(creneau)
                except RuntimeError as erreur:
                    brouillon.alertes.append(str(erreur))

        c.registre.mettre_a_jour(brouillon)
        return brouillon

    @app.post("/brouillons/{id}/refuser")
    def refuser(id: str) -> BrouillonEnregistre:
        brouillon = en_attente(id)
        brouillon.statut = "refuse"
        if not c.registre.decider(brouillon):
            raise HTTPException(409, "Brouillon déjà traité")
        return brouillon

    return app
