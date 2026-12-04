"""Extraction du texte, des tableaux et des figures d'une page PDF avec PyMuPDF (imposé)."""
from __future__ import annotations

import io
import re
from dataclasses import dataclass, field

import fitz  # PyMuPDF
from PIL import Image

from .decoupage import nettoyer

RE_LEGENDE_FIG = re.compile(r"^\s*Figure\s+\d+(\.\d+)?\s*[–\-:]", re.I)
RE_LEGENDE_TAB = re.compile(r"^\s*Tableau\s+\d+\s*[–\-:]", re.I)
TAILLE_MIN_FIGURE = 60  # points PDF : en dessous, logo ou puce, ignoré


@dataclass
class TableauExtrait:
    bbox: tuple
    lignes: list[list[str]]
    legende: str = ""

    def markdown(self) -> str:
        if not self.lignes:
            return ""
        propre = [[(c or "").replace("\n", " ").strip() for c in l] for l in self.lignes]
        entete, corps = propre[0], propre[1:]
        md = ["| " + " | ".join(entete) + " |", "|" + "---|" * len(entete)]
        md += ["| " + " | ".join(l) + " |" for l in corps]
        return "\n".join(md)


@dataclass
class FigureExtraite:
    bbox: tuple
    image: Image.Image
    legende: str = ""


@dataclass
class PageExtraite:
    numero: int
    blocs: list[str] = field(default_factory=list)       # paragraphes hors tableaux et légendes
    tableaux: list[TableauExtrait] = field(default_factory=list)
    figures: list[FigureExtraite] = field(default_factory=list)
    texte_brut: str = ""


def _dans(bbox_bloc, bbox_zone, marge: float = 2.0) -> bool:
    x0, y0, x1, y1 = bbox_bloc
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    zx0, zy0, zx1, zy1 = bbox_zone
    return zx0 - marge <= cx <= zx1 + marge and zy0 - marge <= cy <= zy1 + marge


def _legende_proche(blocs_txt, bbox, motif, sous: bool) -> str:
    """Légende la plus proche (sous la figure, au-dessus du tableau)."""
    meilleur, dist_min = "", 1e9
    for (x0, y0, x1, y1, txt) in blocs_txt:
        premiere = txt.strip().splitlines()[0] if txt.strip() else ""
        if not motif.match(premiere):
            continue
        dist = (y0 - bbox[3]) if sous else (bbox[1] - y1)
        if -5 <= dist < dist_min:
            meilleur, dist_min = " ".join(txt.split()), dist
    if not meilleur:  # repli : seule légende du bon type sur la page
        cands = [" ".join(t.split()) for (*_, t) in blocs_txt if motif.match(t.strip())]
        if len(cands) == 1:
            meilleur = cands[0]
    return meilleur


def extraire_page(page: "fitz.Page", dpi_figures: int = 150) -> PageExtraite:
    res = PageExtraite(numero=page.number + 1)
    res.texte_brut = page.get_text("text")

    blocs_txt = [(b[0], b[1], b[2], b[3], b[4]) for b in page.get_text("blocks") if b[6] == 0]

    # Tableaux (PyMuPDF >= 1.23 : find_tables)
    zones_tab = []
    try:
        for t in page.find_tables().tables:
            lignes = t.extract()
            if len(lignes) < 2:
                continue
            tab = TableauExtrait(bbox=tuple(t.bbox), lignes=lignes)
            tab.legende = _legende_proche(blocs_txt, t.bbox, RE_LEGENDE_TAB, sous=False)
            res.tableaux.append(tab)
            zones_tab.append(t.bbox)
    except Exception:  # pragma: no cover - page sans tableau détectable
        pass

    # Figures : images intégrées, rendues dans leur cadre (le masque alpha est appliqué)
    vus = set()
    for img in page.get_images(full=True):
        xref = img[0]
        for rect in page.get_image_rects(xref):
            if rect.width < TAILLE_MIN_FIGURE or rect.height < TAILLE_MIN_FIGURE:
                continue
            cle = tuple(round(v) for v in rect)
            if cle in vus:
                continue
            vus.add(cle)
            pix = page.get_pixmap(clip=rect, dpi=dpi_figures)
            image = Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")
            fig = FigureExtraite(bbox=tuple(rect), image=image)
            fig.legende = _legende_proche(blocs_txt, tuple(rect), RE_LEGENDE_FIG, sous=True)
            res.figures.append(fig)

    # Paragraphes : hors tableaux, hors légendes (reprises dans leurs propres éléments)
    for (x0, y0, x1, y1, txt) in sorted(blocs_txt, key=lambda b: (round(b[1]), b[0])):
        if any(_dans((x0, y0, x1, y1), z) for z in zones_tab):
            continue
        premiere = txt.strip().splitlines()[0] if txt.strip() else ""
        if RE_LEGENDE_FIG.match(premiere) or RE_LEGENDE_TAB.match(premiere):
            continue
        propre = nettoyer(txt)
        if propre:
            res.blocs.append(propre.replace("\n", " ") if not _est_liste(propre) else propre)
    return res


def _est_liste(texte: str) -> bool:
    return texte.lstrip().startswith(("•", "-", "–"))


def rendre_page(page: "fitz.Page", dpi: int) -> Image.Image:
    pix = page.get_pixmap(dpi=dpi)
    return Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")
