import pytest

from app.rag import BaseDocumentaire, charger_documents, decouper
from tests.conftest import DATA_DIR, base_en_memoire

DOCUMENTS = charger_documents(DATA_DIR)


@pytest.fixture
async def base() -> BaseDocumentaire:
    base = base_en_memoire()
    await base.indexer(DOCUMENTS)
    return base


def test_un_passage_par_section_avec_ses_titres() -> None:
    passages = decouper(
        "zone.md", "# Zone\n\n## Où ?\nIntro.\n\n### Zone 1\nAngers.\n\n## Horaires\n8 h-18 h\n"
    )
    assert [(p.id, p.section, p.texte) for p in passages] == [
        ("zone.md#ou", "Zone › Où ?", "Intro."),
        ("zone.md#ou-zone-1", "Zone › Où ? › Zone 1", "Angers."),
        ("zone.md#horaires", "Zone › Horaires", "8 h-18 h"),
    ]


def test_tous_les_documents_sont_decoupes_avec_des_ids_uniques() -> None:
    fichiers = {p.id.split("#")[0] for p in DOCUMENTS}
    assert fichiers == {"conditions-generales.md", "faq.md", "garanties.md", "zone-intervention.md"}
    ids = [p.id for p in DOCUMENTS]
    assert len(ids) == len(set(ids))


@pytest.mark.anyio
async def test_recherche_renvoie_le_passage_pertinent(base: BaseDocumentaire) -> None:
    passages = await base.chercher("garantie sur une réparation de fuite")
    assert passages[0].id == "garanties.md#garantie-sur-nos-reparations"
    assert len(passages) == 4


@pytest.mark.anyio
async def test_reindexer_remplace_la_collection(base: BaseDocumentaire) -> None:
    await base.indexer(DOCUMENTS)
    assert (await base.client.count("documents_artisan")).count == len(DOCUMENTS)
