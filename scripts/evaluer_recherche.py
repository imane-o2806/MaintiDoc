"""Première évaluation de la recherche : deux configurations, 20 questions.

    python scripts/evaluer_recherche.py
    python scripts/evaluer_recherche.py --questions eval/questions_test.csv --sortie eval/resultats_evaluation.csv

Pour chaque question et configuration (texte seul ; texte + images fusionnés) :
top 10, rang du premier élément attendu, « trouvé dans le top 5 » (oui/non).
Bonus : Recall@5 et MRR@10 sur les questions qui ont un élément attendu ; les questions
« acces » sont vérifiées à part (aucun résultat ne doit venir d'un document interdit).
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path

import _chemin  # noqa: F401
from PIL import Image

from src.config import RACINE
from src.recherche.evaluation import lire_questions, mrr_at, rang_premier_bon, recall_at
from src.systeme import Systeme

CONFIGS = {"texte": "texte seul (BGE-M3)", "multimodal": "texte + images (RRF)"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--questions", default=str(RACINE / "eval" / "questions_test.csv"))
    ap.add_argument("--sortie", default=str(RACINE / "eval" / "resultats_evaluation.csv"))
    ap.add_argument("--k", type=int, default=10)
    args = ap.parse_args()

    questions = lire_questions(Path(args.questions))
    dossier_q = Path(args.questions).parent
    sys_ = Systeme()
    lignes, rangs = [], {c: [] for c in CONFIGS}
    fuites = 0

    for q in questions:
        photo = Image.open(dossier_q / q.photo).convert("RGB") if q.photo else None
        for config in CONFIGS:
            t0 = time.perf_counter()
            res = sys_.moteur.rechercher(q.question, q.utilisateur, photo=photo, mode=config, k=args.k)
            duree = time.perf_counter() - t0
            docs = [(r.document_id, r.page) for r in res]
            interdits = [r.document_id for r in res if not sys_.acces.peut_voir(q.utilisateur, r.document_id)]
            fuites += len(interdits)
            rang = None if q.est_acces else rang_premier_bon(docs, q.attendus)
            if not q.est_acces:
                rangs[config].append(rang)
            lignes.append({
                "question_id": q.question_id,
                "type_question": q.type_question,
                "utilisateur": q.utilisateur,
                "photo": "oui" if q.photo else "non",
                "configuration": config,
                "elements_attendus": q.attendu_brut,
                "top5": " ; ".join(f"{d} p.{p} ({r.type_element})" for (d, p), r in zip(docs[:5], res[:5])),
                "rang_premier_attendu": rang if rang is not None else "",
                "attendu_dans_top5": ("sans objet" if q.est_acces else ("oui" if rang and rang <= 5 else "non")),
                "rr_at_10": "" if q.est_acces else round(1 / rang, 4) if rang and rang <= 10 else 0,
                "documents_interdits_renvoyes": len(interdits),
                "temps_s": round(duree, 2),
            })
            print(f"{q.question_id} [{config:10}] rang={rang} top1={docs[0] if docs else '-'}")

    sortie = Path(args.sortie)
    sortie.parent.mkdir(parents=True, exist_ok=True)
    with sortie.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(lignes[0].keys()))
        w.writeheader()
        w.writerows(lignes)

    resume = {
        "questions": len(questions),
        "questions_avec_attendu": len(rangs["texte"]),
        "questions_acces": sum(q.est_acces for q in questions),
        "documents_interdits_renvoyes": fuites,
        "configurations": {
            c: {"libelle": CONFIGS[c],
                "top5_trouves": sum(1 for r in rangs[c] if r and r <= 5),
                "recall_at_5": round(recall_at(rangs[c], 5), 3),
                "mrr_at_10": round(mrr_at(rangs[c], 10), 3)}
            for c in CONFIGS
        },
    }
    (sortie.parent / "metriques_recherche.json").write_text(json.dumps(resume, ensure_ascii=False, indent=2),
                                                            encoding="utf-8")
    print(json.dumps(resume, ensure_ascii=False, indent=2))
    return 0 if fuites == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
