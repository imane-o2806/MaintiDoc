"""Relance toute l'ingestion et l'indexation depuis le dossier du corpus.

    python scripts/ingest.py --corpus corpus/
    python scripts/ingest.py --corpus corpus/ --limite 5        # chaîne complète sur 5 documents
    python scripts/ingest.py --corpus corpus/ --etapes ingestion # sans recalcul des index

Sorties : data/elements.jsonl (+ PostgreSQL), originaux dans MinIO (ou data/objets en mode local),
collections Qdrant maintidoc_texte et maintidoc_images, data/rapport_ingestion.json.
"""
from __future__ import annotations

import argparse
import json
import logging
import platform
import sys
import time
from collections import Counter
from pathlib import Path

import _chemin  # noqa: F401

from src.config import charger_config
from src.indexation.encodeurs import INFOS_MODELES
from src.indexation.indexeur import indexer
from src.ingestion.elements import ecrire_jsonl, lire_jsonl
from src.ingestion.ocr import creer_ocr
from src.ingestion.pipeline import Ingesteur
from src.inventaire import charger_inventaire, verifier_inventaire
from src.systeme import Systeme


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--corpus", default=None, help="dossier contenant inventaire.csv (défaut : corpus/)")
    ap.add_argument("--etapes", default="ingestion,indexation")
    ap.add_argument("--limite", type=int, default=0, help="ne traiter que les N premiers documents")
    ap.add_argument("--ocr", default=None, help="tesseract | easyocr (défaut : MAINTIDOC_OCR)")
    ap.add_argument("--stockage", default=None, help="serveurs | local")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    surcharges = {}
    if args.corpus:
        surcharges["corpus"] = Path(args.corpus).resolve()
    if args.ocr:
        surcharges["ocr_moteur"] = args.ocr
    if args.stockage:
        surcharges["stockage"] = args.stockage
    cfg = charger_config(**surcharges)
    sys_ = Systeme(cfg)
    etapes = set(args.etapes.split(","))
    rapport = {"machine": {"systeme": platform.platform(), "processeur": platform.processor(),
                           "python": platform.python_version()},
               "configuration": {"modele_texte": cfg.modele_texte, "modele_image": cfg.modele_image,
                                 "ocr": cfg.ocr_moteur, "taille_passage": cfg.taille_passage,
                                 "stockage": cfg.stockage, "qdrant": cfg.qdrant_url}}

    if "ingestion" in etapes:
        fiches = charger_inventaire(cfg.inventaire)
        anomalies = verifier_inventaire(fiches, cfg.corpus)
        for a in anomalies:
            logging.warning("Inventaire : %s", a)
        if any("fichier absent" in a for a in anomalies):
            logging.error("Fichiers manquants : corrigez l'inventaire ou le corpus.")
            return 1
        liste = list(fiches.values())[: args.limite or None]
        besoin_ocr = any(f.est_scanne or f.est_image for f in liste)
        ocr = creer_ocr(cfg.ocr_moteur, cfg.tesseract_cmd) if besoin_ocr else None
        ing = Ingesteur(cfg.corpus, sys_.depot, ocr, cfg.taille_passage, cfg.ocr_dpi)
        t0 = time.perf_counter()
        elements = []
        for fiche in liste:
            nouveaux = ing.ingerer(fiche)
            logging.info("%-32s %3d éléments", fiche.document_id, len(nouveaux))
            elements += nouveaux
        ecrire_jsonl(elements, cfg.fichier_elements)
        sys_.meta.enregistrer(elements)
        rapport["ingestion"] = {
            "documents": len(liste), "elements": len(elements),
            "par_type": dict(Counter(e.type_element for e in elements)),
            "temps_s": round(time.perf_counter() - t0, 1),
            "ocr": {"moteur": getattr(ocr, "nom", None), "pages": ing.stats["pages_ocr"],
                    "temps_s": round(ing.stats["temps_ocr_s"], 1)},
            "anomalies_inventaire": anomalies,
        }
    else:
        elements = lire_jsonl(cfg.fichier_elements)

    if "indexation" in etapes:
        t0 = time.perf_counter()
        enc_t, enc_i = sys_.enc_texte, sys_.enc_image
        rapport["chargement_modeles_s"] = round(time.perf_counter() - t0, 1)
        rapport["indexation"] = indexer(elements, sys_.magasin, enc_t, enc_i, sys_.depot)
        rapport["modeles"] = {cfg.modele_texte: INFOS_MODELES.get(cfg.modele_texte, {}),
                              cfg.modele_image: INFOS_MODELES.get(cfg.modele_image, {})}

    sortie = cfg.donnees / "rapport_ingestion.json"
    sortie.parent.mkdir(parents=True, exist_ok=True)
    sortie.write_text(json.dumps(rapport, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(rapport, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
