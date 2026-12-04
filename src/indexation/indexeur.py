"""Construction des deux index : texte (BGE-M3) et visuel (encodeur CLIP multilingue)."""
from __future__ import annotations

import io
import time

from PIL import Image

from ..ingestion.elements import Element
from .magasin_qdrant import COLL_IMAGES, COLL_TEXTE, MagasinVecteurs


def indexer(elements: list[Element], magasin: MagasinVecteurs, enc_texte, enc_image, depot) -> dict:
    stats = {}
    # Index textuel : passages, tableaux, légendes de figures, textes OCR, descriptions de photos
    textuels = [e for e in elements if e.texte_indexe.strip()]
    t0 = time.perf_counter()
    vecteurs = enc_texte.encoder_passages([e.texte_indexe for e in textuels])
    magasin.recreer(COLL_TEXTE, len(vecteurs[0]))
    magasin.inserer(COLL_TEXTE, [e.payload() for e in textuels], vecteurs)
    stats["index_texte"] = {"elements": len(textuels), "temps_s": round(time.perf_counter() - t0, 1)}

    # Index visuel : figures, photos, pages scannées (originaux lus dans le dépôt)
    visuels = [e for e in elements if e.est_visuel]
    t0 = time.perf_counter()
    images = [Image.open(io.BytesIO(depot.lire(e.cle_image))).convert("RGB") for e in visuels]
    vecteurs = enc_image.encoder_images(images) if images else []
    magasin.recreer(COLL_IMAGES, getattr(enc_image, "dim", len(vecteurs[0]) if vecteurs else 512))
    if visuels:
        magasin.inserer(COLL_IMAGES, [e.payload() for e in visuels], vecteurs)
    stats["index_images"] = {"elements": len(visuels), "temps_s": round(time.perf_counter() - t0, 1)}
    return stats
