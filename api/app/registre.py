import sqlite3
import uuid
from contextlib import closing
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, computed_field

from app.pipeline import Resultat
from app.schemas import Demande


class EmailClient(BaseModel):
    destinataire: str
    objet: str
    texte: str


class BrouillonEnregistre(BaseModel):
    id: str
    statut: Literal["en_attente", "valide", "refuse"] = "en_attente"
    demande: Demande
    resultat: Resultat
    creneaux_reserves: list[int] = []
    alertes: list[str] = []

    @computed_field  # type: ignore[prop-decorator]
    @property
    def email_client(self) -> EmailClient:
        objet = self.demande.objet
        return EmailClient(
            destinataire=self.demande.expediteur_email,
            objet=f"Re: {objet}" if objet else "Votre demande à Plomberie Durand",
            texte=self.resultat.brouillon.reponse_client,
        )


class RegistreBrouillons:
    def __init__(self, chemin: Path) -> None:
        self.chemin = chemin
        self._executer(
            "CREATE TABLE IF NOT EXISTS brouillons "
            "(id TEXT PRIMARY KEY, statut TEXT NOT NULL, donnees TEXT NOT NULL)"
        )

    def creer(self, demande: Demande, resultat: Resultat) -> BrouillonEnregistre:
        brouillon = BrouillonEnregistre(
            id=uuid.uuid4().hex[:12], demande=demande, resultat=resultat
        )
        self._executer(
            "INSERT INTO brouillons VALUES (?, ?, ?)",
            brouillon.id,
            brouillon.statut,
            brouillon.model_dump_json(),
        )
        return brouillon

    def lire(self, id: str) -> BrouillonEnregistre | None:
        with closing(sqlite3.connect(self.chemin)) as db:
            ligne = db.execute("SELECT donnees FROM brouillons WHERE id = ?", (id,)).fetchone()
        return BrouillonEnregistre.model_validate_json(ligne[0]) if ligne else None

    def decider(self, brouillon: BrouillonEnregistre) -> bool:
        modifies = self._executer(
            "UPDATE brouillons SET statut = ?, donnees = ? WHERE id = ? AND statut = 'en_attente'",
            brouillon.statut,
            brouillon.model_dump_json(),
            brouillon.id,
        )
        return modifies == 1

    def mettre_a_jour(self, brouillon: BrouillonEnregistre) -> None:
        self._executer(
            "UPDATE brouillons SET donnees = ? WHERE id = ?",
            brouillon.model_dump_json(),
            brouillon.id,
        )

    def _executer(self, sql: str, *parametres: str) -> int:
        with closing(sqlite3.connect(self.chemin)) as db, db:
            return db.execute(sql, parametres).rowcount
