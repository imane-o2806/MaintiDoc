"""Contrôle d'accès par groupes (point de contrôle C1 du livrable 1).

Règles :
1. Les groupes d'un utilisateur viennent de config/utilisateurs.yaml ; ceux d'un document
   de inventaire.csv (colonne groupe_acces). Aucune autre source.
2. Un utilisateur voit un document si et seulement si les deux ensembles se croisent.
3. Utilisateur inconnu, ou sans groupe : tout est refusé (refus par défaut).
4. Le filtre est appliqué dans la requête vectorielle (src/indexation/magasin_qdrant.py)
   ET à l'ouverture d'une page ou d'une image (ouvrir_document, utilisé par l'API).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

from ..inventaire import FicheDocument, charger_inventaire


class UtilisateurInconnu(PermissionError):
    pass


class AccesRefuse(PermissionError):
    pass


@dataclass(frozen=True)
class Utilisateur:
    identifiant: str
    nom: str
    groupes: frozenset[str]


def charger_utilisateurs(chemin: Path | str) -> dict[str, Utilisateur]:
    with Path(chemin).open(encoding="utf-8") as f:
        donnees = yaml.safe_load(f) or {}
    utilisateurs = {}
    for ident, info in (donnees.get("utilisateurs") or {}).items():
        groupes = frozenset(info.get("groupes") or [])
        utilisateurs[ident] = Utilisateur(ident, info.get("nom", ident), groupes)
    return utilisateurs


class ControleAcces:
    def __init__(self, utilisateurs: dict[str, Utilisateur], fiches: dict[str, FicheDocument]):
        self.utilisateurs = utilisateurs
        self.groupes_docs = {d: frozenset(f.groupes_acces) for d, f in fiches.items()}

    @classmethod
    def depuis_fichiers(cls, chemin_utilisateurs, chemin_inventaire) -> "ControleAcces":
        return cls(charger_utilisateurs(chemin_utilisateurs), charger_inventaire(chemin_inventaire))

    def groupes(self, utilisateur: str) -> frozenset[str]:
        u = self.utilisateurs.get(utilisateur)
        if u is None:
            raise UtilisateurInconnu(f"Utilisateur inconnu : {utilisateur!r}")
        if not u.groupes:
            raise AccesRefuse(f"{utilisateur} n'appartient à aucun groupe")
        return u.groupes

    def peut_voir(self, utilisateur: str, document_id: str) -> bool:
        try:
            g_user = self.groupes(utilisateur)
        except PermissionError:
            return False
        g_doc = self.groupes_docs.get(document_id)
        return bool(g_doc) and not g_user.isdisjoint(g_doc)

    def ouvrir_document(self, utilisateur: str, document_id: str) -> None:
        """À appeler avant de servir une page ou une image. Lève AccesRefuse sinon.
        Un document inexistant est traité comme interdit (on ne révèle pas son existence)."""
        if not self.peut_voir(utilisateur, document_id):
            raise AccesRefuse(f"Accès refusé à {document_id} pour {utilisateur}")

    def documents_autorises(self, utilisateur: str) -> set[str]:
        return {d for d in self.groupes_docs if self.peut_voir(utilisateur, d)}
