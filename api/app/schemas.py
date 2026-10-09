from typing import Literal

from pydantic import BaseModel, Field


class Demande(BaseModel):
    expediteur_nom: str
    expediteur_email: str
    objet: str = ""
    texte: str


class LigneProposee(BaseModel):
    code: str = Field(description="Code exact de la prestation dans le catalogue, ex. FUI-03")
    libelle: str = Field(description="Libellé recopié du catalogue")
    quantite: float = Field(gt=0, description="Quantité dans l'unité de la prestation")
    prix_unitaire_ht: float = Field(description="Prix HT recopié tel quel du catalogue")


class Brouillon(BaseModel):
    action: Literal["repondre_question", "preparer_devis", "proposer_creneaux", "refuser"] = Field(
        description=(
            "repondre_question : question sur les tarifs, la zone, les garanties… ; "
            "preparer_devis : le client demande un prix pour des travaux identifiables ; "
            "proposer_creneaux : le client demande une visite ou une intervention ; "
            "refuser : prestation absente du catalogue ou adresse hors zone."
        )
    )
    resume: str = Field(description="Résumé de la demande en une phrase, pour l'artisan")
    reponse_client: str = Field(description="Texte de l'e-mail de réponse au client")
    lignes_devis: list[LigneProposee] = Field(
        default_factory=list, description="Lignes du devis (action preparer_devis uniquement)"
    )
    creneaux_proposes: list[int] = Field(
        default_factory=list,
        description="Ids de 2 ou 3 créneaux libres (action proposer_creneaux uniquement)",
    )
    sources: list[str] = Field(
        default_factory=list,
        description="Ids des passages (chercher_documents) sur lesquels s'appuie la réponse",
    )
