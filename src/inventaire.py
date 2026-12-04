"""Lecture et validation de inventaire.csv (source unique des métadonnées)."""
from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

COLONNES_OBLIGATOIRES = [
    "document_id", "fichier", "titre", "famille_equipement", "equipement_id",
    "type_document", "version", "nb_pages", "format", "groupe_acces",
]
FORMATS_CONNUS = {"pdf_texte", "pdf_scanne", "image"}


def separer_liste(valeur: str) -> list[str]:
    """« techniciens_clim ; responsables » -> ['techniciens_clim', 'responsables']."""
    return [v.strip() for v in (valeur or "").split(";") if v.strip()]


@dataclass(frozen=True)
class FicheDocument:
    document_id: str
    fichier: str
    titre: str
    famille: str
    equipement_id: tuple[str, ...]
    type_document: str
    version: str
    nb_pages: int
    format: str
    elements_visuels: str
    groupes_acces: tuple[str, ...]
    usage_test: str

    @property
    def est_scanne(self) -> bool:
        return self.format == "pdf_scanne"

    @property
    def est_image(self) -> bool:
        return self.format == "image"


def charger_inventaire(chemin: Path | str) -> dict[str, FicheDocument]:
    chemin = Path(chemin)
    with chemin.open(encoding="utf-8-sig", newline="") as f:
        lecteur = csv.DictReader(f)
        manquantes = [c for c in COLONNES_OBLIGATOIRES if c not in (lecteur.fieldnames or [])]
        if manquantes:
            raise ValueError(f"Colonnes manquantes dans {chemin.name} : {manquantes}")
        fiches: dict[str, FicheDocument] = {}
        for ligne in lecteur:
            doc_id = ligne["document_id"].strip()
            if doc_id in fiches:
                raise ValueError(f"document_id en double : {doc_id}")
            groupes = tuple(separer_liste(ligne["groupe_acces"]))
            if not groupes:
                raise ValueError(f"{doc_id} : aucun groupe d'accès (refusé par principe)")
            fiches[doc_id] = FicheDocument(
                document_id=doc_id,
                fichier=ligne["fichier"].strip(),
                titre=ligne["titre"].strip(),
                famille=ligne["famille_equipement"].strip(),
                equipement_id=tuple(separer_liste(ligne["equipement_id"])),
                type_document=ligne["type_document"].strip(),
                version=ligne["version"].strip(),
                nb_pages=int(ligne["nb_pages"]),
                format=ligne["format"].strip(),
                elements_visuels=ligne.get("elements_visuels", "").strip(),
                groupes_acces=groupes,
                usage_test=ligne.get("usage_test", "").strip(),
            )
    return fiches


def verifier_inventaire(fiches: dict[str, FicheDocument], corpus: Path) -> list[str]:
    """Renvoie la liste des anomalies (fichier absent, format inconnu, nb de pages faux)."""
    anomalies = []
    for fiche in fiches.values():
        chemin = corpus / fiche.fichier
        if not chemin.exists():
            anomalies.append(f"{fiche.document_id} : fichier absent ({fiche.fichier})")
            continue
        if fiche.format not in FORMATS_CONNUS:
            anomalies.append(f"{fiche.document_id} : format inconnu « {fiche.format} »")
        if fiche.format != "image":
            try:
                import fitz  # PyMuPDF

                with fitz.open(chemin) as doc:
                    if doc.page_count != fiche.nb_pages:
                        anomalies.append(
                            f"{fiche.document_id} : {doc.page_count} pages, inventaire = {fiche.nb_pages}"
                        )
            except ImportError:  # pragma: no cover
                pass
    return anomalies
