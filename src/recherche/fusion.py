"""Reciprocal Rank Fusion (Cormack, Clarke et Büttcher, 2009).

score_RRF(d) = somme sur les listes L où d apparaît de  poids_L / (k + rang_L(d)),  rang à partir de 1.
k = 60 (valeur de l'article) : atténue l'écart entre le 1er et le 2e rang et ne demande
aucune calibration des scores bruts, qui ne sont pas comparables entre BGE-M3 et CLIP.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ResultatFusionne:
    element_id: str
    score: float
    payload: dict
    rangs: dict[str, int] = field(default_factory=dict)       # liste -> rang (1 = premier)
    scores_bruts: dict[str, float] = field(default_factory=dict)


def rrf(listes: dict[str, list], k: int = 60, poids: dict[str, float] | None = None) -> list[ResultatFusionne]:
    """listes : {nom_liste: [Candidat triés par pertinence décroissante]}."""
    poids = poids or {}
    fusion: dict[str, ResultatFusionne] = {}
    for nom, candidats in listes.items():
        w = poids.get(nom, 1.0)
        vus = set()
        for rang, c in enumerate(candidats, start=1):
            if c.element_id in vus:  # un élément compte une seule fois par liste
                continue
            vus.add(c.element_id)
            r = fusion.setdefault(c.element_id, ResultatFusionne(c.element_id, 0.0, c.payload))
            r.score += w / (k + rang)
            r.rangs[nom] = rang
            r.scores_bruts[nom] = round(c.score, 4)
    return sorted(fusion.values(), key=lambda r: (-r.score, min(r.rangs.values())))
