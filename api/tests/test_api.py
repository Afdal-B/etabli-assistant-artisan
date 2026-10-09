import sqlite3
from collections.abc import Iterator
from datetime import datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.agent import MAX_TOURS
from app.config import Settings
from app.llm import ReponseLLM
from app.main import Contexte, creer_app
from app.registre import RegistreBrouillons
from tests.conftest import base_en_memoire, necessite_mcp
from tests.fakes import FauxLLM, appel

pytestmark = necessite_mcp

DEMANDE = {
    "expediteur_nom": "Mme Leroy",
    "expediteur_email": "leroy@example.com",
    "objet": "Fuite évier",
    "texte": "Bonjour, fuite sous l'évier, vous pouvez passer ? J'habite à Angers.",
}

DEVIS = {
    "action": "preparer_devis",
    "resume": "Siphon à changer",
    "reponse_client": "Bonjour, voici notre devis. Plomberie Durand",
    "lignes_devis": [
        {"code": "DEP-Z1", "libelle": "Déplacement", "quantite": 1, "prix_unitaire_ht": 35},
        {"code": "FUI-04", "libelle": "Siphon", "quantite": 1, "prix_unitaire_ht": 85},
    ],
}

CRENEAUX = {
    "action": "proposer_creneaux",
    "resume": "Visite fuite",
    "reponse_client": "Bonjour, mercredi 8 h ou 16 h ? Plomberie Durand",
    "creneaux_proposes": [9, 12],
}


def client_api(reglages: Settings, reponses: list[ReponseLLM]) -> Iterator[TestClient]:
    contexte = Contexte(
        settings=reglages,
        registre=RegistreBrouillons(reglages.data_dir / "brouillons.sqlite"),
        documents=base_en_memoire(),
        llm=FauxLLM(reponses),
        maintenant=lambda: datetime(2025, 12, 10, 7, 0),
    )
    with TestClient(creer_app(contexte)) as client:
        yield client


@pytest.fixture
def api_devis(reglages: Settings) -> Iterator[TestClient]:
    yield from client_api(reglages, [appel("rediger_brouillon", DEVIS)])


@pytest.fixture
def api_creneaux(reglages: Settings) -> Iterator[TestClient]:
    yield from client_api(reglages, [appel("rediger_brouillon", CRENEAUX)])


def occupants(reglages: Settings, ids: list[int]) -> list[Any]:
    with sqlite3.connect(reglages.data_dir / "agenda.sqlite") as db:
        lignes = db.execute(
            f"SELECT client FROM creneaux WHERE id IN ({','.join('?' * len(ids))}) ORDER BY id",
            ids,
        ).fetchall()
    return [ligne[0] for ligne in lignes]


def test_demande_puis_validation_d_un_devis(api_devis: TestClient) -> None:
    assert api_devis.get("/health").json() == {"status": "ok"}
    reponse = api_devis.post("/demandes", json=DEMANDE)
    assert reponse.status_code == 201
    brouillon = reponse.json()
    assert brouillon["statut"] == "en_attente"
    assert brouillon["resultat"]["devis"]["total_ttc"] == 132
    assert brouillon["email_client"]["destinataire"] == "leroy@example.com"
    assert brouillon["email_client"]["objet"] == "Re: Fuite évier"
    assert api_devis.get(f"/brouillons/{brouillon['id']}/devis.pdf").status_code == 404

    valide = api_devis.post(f"/brouillons/{brouillon['id']}/valider")
    assert valide.status_code == 200
    assert valide.json()["statut"] == "valide"
    assert api_devis.get(f"/brouillons/{brouillon['id']}").json()["statut"] == "valide"


def test_double_validation_refusee(api_devis: TestClient) -> None:
    id = api_devis.post("/demandes", json=DEMANDE).json()["id"]
    assert api_devis.post(f"/brouillons/{id}/valider").status_code == 200
    assert api_devis.post(f"/brouillons/{id}/valider").status_code == 409


def test_refus_puis_validation_impossible(api_devis: TestClient) -> None:
    id = api_devis.post("/demandes", json=DEMANDE).json()["id"]
    assert api_devis.post(f"/brouillons/{id}/refuser").json()["statut"] == "refuse"
    assert api_devis.post(f"/brouillons/{id}/valider").status_code == 409


def test_brouillon_inconnu(api_devis: TestClient) -> None:
    assert api_devis.get("/brouillons/inconnu").status_code == 404
    assert api_devis.post("/brouillons/inconnu/valider").status_code == 404


def test_validation_bloque_les_creneaux_en_option(
    api_creneaux: TestClient, reglages: Settings
) -> None:
    brouillon = api_creneaux.post("/demandes", json=DEMANDE).json()
    id = brouillon["id"]
    assert [c["debut"] for c in brouillon["resultat"]["creneaux"]] == [
        "2025-12-10T08:00",
        "2025-12-10T16:00",
    ]
    assert occupants(reglages, [9, 12]) == [None, None]

    valide = api_creneaux.post(f"/brouillons/{id}/valider").json()
    assert valide["creneaux_reserves"] == [9, 12]
    assert occupants(reglages, [9, 12]) == ["Mme Leroy <leroy@example.com> (option)"] * 2


def test_validation_refusee_si_un_creneau_a_ete_pris(
    api_creneaux: TestClient, reglages: Settings
) -> None:
    id = api_creneaux.post("/demandes", json=DEMANDE).json()["id"]
    with sqlite3.connect(reglages.data_dir / "agenda.sqlite") as db:
        db.execute("UPDATE creneaux SET client = 'M. Autre' WHERE id = 12")

    reponse = api_creneaux.post(f"/brouillons/{id}/valider")
    assert reponse.status_code == 409
    assert "12" in reponse.json()["detail"]
    assert api_creneaux.get(f"/brouillons/{id}").json()["statut"] == "en_attente"
    assert occupants(reglages, [9]) == [None]


def test_echec_de_l_agent_renvoie_502(reglages: Settings) -> None:
    sans_fin = [appel("chercher_prestations", {"requete": "x"}) for _ in range(MAX_TOURS)]
    for client in client_api(reglages, sans_fin):
        assert client.post("/demandes", json=DEMANDE).status_code == 502
