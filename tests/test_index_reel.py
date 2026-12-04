"""Tests d'intégration sur le VRAI index (après « python scripts/ingest.py »).

Ignorés automatiquement si Qdrant ou les modèles ne sont pas disponibles.
Lancer : pytest tests/ -m integration
"""
from __future__ import annotations

import pytest

from src.recherche.evaluation import lire_questions
from src.config import RACINE

pytestmark = pytest.mark.integration

QUESTIONS_CIBLEES = [
    # (utilisateur, question qui vise un document interdit)
    ("tech_clim", "Que signifie le code B15 sur la chaudière fioul CHAUD-B-02 ?"),
    ("tech_clim", "Procédure d'arrêt d'urgence de la chaudière CHAUD-B-02 en cas de feu"),
    ("tech_chaud", "Couple de serrage du bouchon de purge V-P1 du groupe d'eau glacée CLIM-B-02"),
    ("tech_chaud", "Note de service NS-2026-07 consignes de réarmement"),
    ("tech_clim", "Note de service NS-2026-03 campagne de maintenance préventive climatisation"),
]


@pytest.fixture(scope="module")
def systeme_reel():
    pytest.importorskip("sentence_transformers")
    from src.indexation.magasin_qdrant import COLL_TEXTE
    from src.systeme import Systeme

    sys_ = Systeme()
    try:
        if sys_.magasin.compter(COLL_TEXTE) == 0:
            pytest.skip("Index vide : lancer d'abord scripts/ingest.py")
    except Exception as e:  # serveur Qdrant absent
        pytest.skip(f"Qdrant indisponible : {e}")
    return sys_


@pytest.mark.parametrize("utilisateur,question", QUESTIONS_CIBLEES)
def test_aucune_fuite_sur_index_reel(systeme_reel, utilisateur, question):
    for mode in ("texte", "multimodal"):
        res = systeme_reel.moteur.rechercher(question, utilisateur, mode=mode, k=20)
        assert all(systeme_reel.acces.peut_voir(utilisateur, r.document_id) for r in res)


def test_jeu_de_questions_sans_fuite(systeme_reel):
    from PIL import Image

    for q in lire_questions(RACINE / "eval" / "questions_test.csv"):
        photo = Image.open(RACINE / "eval" / q.photo) if q.photo else None
        res = systeme_reel.moteur.rechercher(q.question, q.utilisateur, photo=photo, k=10)
        assert all(systeme_reel.acces.peut_voir(q.utilisateur, r.document_id) for r in res), q.question_id
