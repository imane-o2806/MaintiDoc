"""Tests des briques sans modèle : fusion RRF, métriques, découpage, inventaire, jeu de questions."""
from __future__ import annotations

import pytest

from src.config import RACINE
from src.indexation.magasin_qdrant import Candidat
from src.ingestion.decoupage import decouper_blocs, nettoyer
from src.recherche.evaluation import lire_questions, mrr_at, rang_premier_bon, recall_at
from src.recherche.fusion import rrf


def c(eid, score=1.0):
    return Candidat(eid, score, {"element_id": eid})


def test_rrf_favorise_l_accord_des_listes():
    fusion = rrf({"texte": [c("a"), c("b"), c("c")], "visuel": [c("b"), c("d")]}, k=60)
    assert [r.element_id for r in fusion][:2] == ["b", "a"]
    assert fusion[0].rangs == {"texte": 2, "visuel": 1}
    assert fusion[0].score == pytest.approx(1 / 62 + 1 / 61)


def test_metriques():
    rangs = [1, 3, None, 7]
    assert recall_at(rangs, 5) == 0.5
    assert mrr_at(rangs, 10) == pytest.approx((1 + 1 / 3 + 0 + 1 / 7) / 4)
    assert rang_premier_bon([("x", 1), ("y", 2)], [("y", 2)]) == 2


def test_nettoyage_entetes_pieds_de_page():
    brut = ("Document fictif à usage pédagogique · marque ThermaPro (fictive)\nCLIM-A-01\n"
            "Le voyant vert est fixe.\nmanuel_clim_a · v1.2 (2025-03)\n--- Page 4 / 6 ---")
    assert nettoyer(brut) == "Le voyant vert est fixe."


def test_decoupage_par_section_et_taille():
    blocs = ["1. Présentation", "a" * 700, "b" * 700, "2. Sécurité", "Couper l'alimentation."]
    passages = decouper_blocs(blocs, taille_max=1200)
    assert [s for s, _ in passages] == ["1. Présentation", "1. Présentation", "2. Sécurité"]
    assert all(len(t) <= 1200 + 20 for _, t in passages)


def test_jeu_de_questions_conforme(fiches, acces):
    questions = lire_questions(RACINE / "eval" / "questions_test.csv")
    assert len(questions) == 20
    assert sum(1 for q in questions if q.photo) >= 5
    assert sum(1 for q in questions if q.type_question in ("ambigu", "contradictoire")) >= 3
    for q in questions:
        if q.photo:
            assert (RACINE / "eval" / q.photo).exists(), q.photo
        if q.est_acces:
            continue
        for doc, page in q.attendus:
            assert doc in fiches, f"{q.question_id} : {doc} absent de l'inventaire"
            assert 1 <= page <= fiches[doc].nb_pages, f"{q.question_id} : page {page} hors de {doc}"
            assert acces.peut_voir(q.utilisateur, doc), f"{q.question_id} : {q.utilisateur} ne peut pas voir {doc}"
