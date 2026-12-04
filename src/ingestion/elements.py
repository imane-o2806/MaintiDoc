"""Élément recherchable : unité indexée et citée (passage, tableau, figure, photo, page scannée)."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

TYPES_ELEMENT = ("texte", "tableau", "figure", "photo", "page_scannee")
# Types qui ont une image originale et vont dans l'index visuel
TYPES_VISUELS = ("figure", "photo", "page_scannee")


@dataclass
class Element:
    element_id: str            # ex. manuel_clim_a_p04_tab01
    document_id: str
    version: str
    page: int                  # numéro de page du PDF (1 = première page)
    type_element: str          # voir TYPES_ELEMENT
    texte: str                 # contenu brut (passage, tableau en markdown, légende, OCR)
    texte_indexe: str          # texte embarqué = en-tête de contexte + texte
    equipement_id: list[str]
    famille: str
    groupes_acces: list[str]
    titre_document: str
    type_document: str
    format: str
    section: str = ""
    legende: str = ""
    cle_image: str | None = None   # clé de l'original dans le dépôt d'objets (figure, photo, page scannée)
    cle_page: str | None = None    # clé du rendu de la page d'origine (citations, VLM semaine 3)
    source_texte: str = "pymupdf"  # pymupdf | ocr_tesseract | ocr_easyocr | inventaire
    bbox: list[float] | None = None
    usage_test: str = ""
    extra: dict = field(default_factory=dict)

    def payload(self) -> dict:
        return asdict(self)

    @property
    def est_visuel(self) -> bool:
        return self.type_element in TYPES_VISUELS and self.cle_image is not None


def identifiant(document_id: str, page: int, type_element: str, rang: int) -> str:
    abrev = {"texte": "txt", "tableau": "tab", "figure": "fig", "photo": "img", "page_scannee": "scan"}
    return f"{document_id}_p{page:02d}_{abrev[type_element]}{rang:02d}"


def ecrire_jsonl(elements: list[Element], chemin: Path) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with chemin.open("w", encoding="utf-8") as f:
        for e in elements:
            f.write(json.dumps(e.payload(), ensure_ascii=False) + "\n")


def lire_jsonl(chemin: Path) -> list[Element]:
    with chemin.open(encoding="utf-8") as f:
        return [Element(**json.loads(l)) for l in f if l.strip()]
