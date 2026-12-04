"""Chaîne d'ingestion : inventaire -> extraction / OCR -> découpage -> éléments + originaux."""
from __future__ import annotations

import io
import logging
import time
from pathlib import Path

import fitz
from PIL import Image

from ..inventaire import FicheDocument
from .decoupage import decouper_blocs, entete_contexte, lignes_en_blocs, nettoyer
from .elements import Element, identifiant
from .extraction_pdf import extraire_page, rendre_page

log = logging.getLogger(__name__)
DPI_PAGES = 130  # rendus de pages conservés pour l'affichage et le VLM


def _png(image: Image.Image) -> bytes:
    tampon = io.BytesIO()
    image.save(tampon, format="PNG", optimize=True)
    return tampon.getvalue()


def _base(fiche: FicheDocument, page: int, type_element: str, rang: int, **kw) -> Element:
    return Element(
        element_id=identifiant(fiche.document_id, page, type_element, rang),
        document_id=fiche.document_id,
        version=fiche.version,
        page=page,
        type_element=type_element,
        equipement_id=list(fiche.equipement_id),
        famille=fiche.famille,
        groupes_acces=list(fiche.groupes_acces),
        titre_document=fiche.titre,
        type_document=fiche.type_document,
        format=fiche.format,
        usage_test=fiche.usage_test,
        **kw,
    )


class Ingesteur:
    def __init__(self, corpus: Path, depot, ocr=None, taille_passage: int = 1200, ocr_dpi: int = 300,
                 ocr_photos: bool = True):
        self.corpus = Path(corpus)
        self.depot = depot
        self.ocr = ocr
        self.taille_passage = taille_passage
        self.ocr_dpi = ocr_dpi
        self.ocr_photos = ocr_photos
        self.stats: dict[str, float] = {"temps_ocr_s": 0.0, "pages_ocr": 0}

    # ------------------------------------------------------------------ documents
    def ingerer(self, fiche: FicheDocument) -> list[Element]:
        chemin = self.corpus / fiche.fichier
        if fiche.est_image:
            return self._ingerer_photo(fiche, chemin)
        return self._ingerer_pdf(fiche, chemin)

    def _passages(self, fiche, page, blocs, source, cle_page, section_initiale="") -> list[Element]:
        elements = []
        for rang, (section, texte) in enumerate(
            decouper_blocs(blocs, self.taille_passage, section_initiale), start=1
        ):
            elements.append(_base(
                fiche, page, "texte", rang, texte=texte, section=section, source_texte=source, cle_page=cle_page,
                texte_indexe=f"{entete_contexte(fiche.titre, list(fiche.equipement_id), section)}\n{texte}",
            ))
        return elements

    def _ingerer_pdf(self, fiche: FicheDocument, chemin: Path) -> list[Element]:
        elements: list[Element] = []
        section = ""
        with fitz.open(chemin) as doc:
            for page in doc:
                num = page.number + 1
                rendu = rendre_page(page, DPI_PAGES)
                cle_page = self.depot.deposer(f"pages/{fiche.document_id}/p{num:02d}.png", _png(rendu))

                if fiche.est_scanne:
                    elements += self._page_scannee(fiche, page, num, cle_page, section)
                    continue

                ext = extraire_page(page)
                passages = self._passages(fiche, num, ext.blocs, "pymupdf", cle_page, section)
                if passages:
                    section = passages[-1].section  # la section continue sur la page suivante
                elements += passages

                for rang, tab in enumerate(ext.tableaux, start=1):
                    md = tab.markdown()
                    texte = f"{tab.legende}\n{md}".strip()
                    elements.append(_base(
                        fiche, num, "tableau", rang, texte=texte, legende=tab.legende, section=section,
                        cle_page=cle_page, bbox=list(tab.bbox),
                        texte_indexe=f"{entete_contexte(fiche.titre, list(fiche.equipement_id), section)}\n{texte}",
                    ))

                for rang, fig in enumerate(ext.figures, start=1):
                    el = _base(
                        fiche, num, "figure", rang, texte=fig.legende or f"Figure page {num}",
                        legende=fig.legende, section=section, cle_page=cle_page, bbox=list(fig.bbox),
                        texte_indexe=f"{entete_contexte(fiche.titre, list(fiche.equipement_id), section)}\n"
                                     f"{fig.legende or 'Figure'}",
                    )
                    el.cle_image = self.depot.deposer(f"figures/{fiche.document_id}/{el.element_id}.png", _png(fig.image))
                    elements.append(el)
        return elements

    def _page_scannee(self, fiche, page, num, cle_page, section) -> list[Element]:
        """Page sans couche texte : OCR, puis passages ; l'image de page est aussi indexée
        visuellement (les figures d'un scan ne peuvent pas être isolées de façon fiable)."""
        if self.ocr is None:
            raise RuntimeError(f"{fiche.document_id} est scanné mais aucun moteur OCR n'est configuré")
        image = rendre_page(page, self.ocr_dpi)
        t0 = time.perf_counter()
        brut = self.ocr.lire(image)
        self.stats["temps_ocr_s"] += time.perf_counter() - t0
        self.stats["pages_ocr"] += 1
        texte = nettoyer(brut)
        source = f"ocr_{self.ocr.nom}"
        elements = self._passages(fiche, num, lignes_en_blocs(texte), source, cle_page, section)
        scan = _base(
            fiche, num, "page_scannee", 1, texte=texte[:2000], source_texte=source, cle_page=cle_page,
            texte_indexe=f"{entete_contexte(fiche.titre, list(fiche.equipement_id), page=num)}\n{texte[:2000]}",
        )
        scan.cle_image = cle_page
        elements.append(scan)
        return elements

    def _ingerer_photo(self, fiche: FicheDocument, chemin: Path) -> list[Element]:
        donnees = chemin.read_bytes()
        ext = chemin.suffix.lower().lstrip(".")
        mime = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp"}.get(ext, "image/jpeg")
        cle = self.depot.deposer(f"photos/{fiche.document_id}.{ext}", donnees, mime)
        description = f"{fiche.titre}. Éléments visibles : {fiche.elements_visuels}."
        source = "inventaire"
        if self.ocr is not None and self.ocr_photos:
            lu = " ".join(nettoyer(self.ocr.lire(Image.open(chemin))).split())
            if sum(c.isalnum() for c in lu) >= 3:
                description += f" Texte lu sur la photo (OCR) : {lu}"
                source = f"inventaire+ocr_{self.ocr.nom}"
        el = _base(
            fiche, 1, "photo", 1, texte=description, legende=fiche.titre, cle_image=cle, cle_page=cle,
            source_texte=source,
            texte_indexe=f"{entete_contexte(fiche.titre, list(fiche.equipement_id))}\n{description}",
        )
        return [el]
