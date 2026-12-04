"""Évaluation de la recherche : correspondance avec les éléments attendus, Recall@5, MRR@10."""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from pathlib import Path

RE_ATTENDU = re.compile(r"^\s*([a-z0-9_]+)\s+p\.?\s*(\d+)\s*$", re.I)
ACCES_REFUSE = "aucun (accès refusé)"


@dataclass
class Question:
    question_id: str
    question: str
    photo: str
    utilisateur: str
    attendus: list[tuple[str, int]]  # (document_id, page) ; vide si accès refusé
    type_question: str
    attendu_brut: str

    @property
    def est_acces(self) -> bool:
        return self.type_question == "acces" or self.attendu_brut.strip().lower().startswith("aucun")


def lire_questions(chemin: Path) -> list[Question]:
    with Path(chemin).open(encoding="utf-8-sig", newline="") as f:
        questions = []
        for l in csv.DictReader(f):
            brut = l["elements_attendus"].strip()
            attendus = []
            if not brut.lower().startswith("aucun"):
                for morceau in brut.split(";"):
                    m = RE_ATTENDU.match(morceau)
                    if not m:
                        raise ValueError(f"{l['question_id']} : élément attendu illisible « {morceau} »")
                    attendus.append((m.group(1), int(m.group(2))))
            questions.append(Question(l["question_id"], l["question"], l.get("photo", "").strip(),
                                      l["utilisateur"].strip(), attendus, l["type_question"].strip(), brut))
    return questions


def rang_premier_bon(resultats: list[tuple[str, int]], attendus: list[tuple[str, int]]) -> int | None:
    """resultats : [(document_id, page)] dans l'ordre ; renvoie le rang (1…) du premier bon, sinon None."""
    cibles = set(attendus)
    for rang, r in enumerate(resultats, start=1):
        if r in cibles:
            return rang
    return None


def recall_at(rangs: list[int | None], k: int = 5) -> float:
    return sum(1 for r in rangs if r is not None and r <= k) / len(rangs) if rangs else 0.0


def mrr_at(rangs: list[int | None], k: int = 10) -> float:
    return sum((1.0 / r) if (r is not None and r <= k) else 0.0 for r in rangs) / len(rangs) if rangs else 0.0
