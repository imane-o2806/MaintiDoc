"""Benchmark OCR (obligatoire) : Tesseract vs EasyOCR sur les PDF scannés du corpus.

    python scripts/benchmark_ocr.py                 # les deux moteurs
    python scripts/benchmark_ocr.py --moteurs tesseract

Mêmes pages (format = pdf_scanne dans l'inventaire), même résolution (300 dpi), même machine.
Qualité : (1) faits clés retrouvés (valeurs, codes, unités) listés à la main dans
eval/ocr_reference/faits_cles.csv (indépendants des moteurs) ; (2) en option, similarité mot à mot
avec une transcription relue à la main (eval/ocr_reference/<document>_pNN.txt), calculée seulement
pour les pages qui ont un tel fichier (ne jamais créer ce fichier à partir de la sortie d'un moteur :
la comparaison favoriserait ce moteur). Temps : chargement + OCR. Mémoire : pic RSS
du processus (et de ses enfants : Tesseract est un exécutable externe).
Résultats : console, eval/benchmark_ocr_detail.json et eval/benchmark_outils.csv.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import time
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

import _chemin  # noqa: F401

from src.config import RACINE, charger_config

LICENCES = {"tesseract": "Apache 2.0", "easyocr": "Apache 2.0"}


def normaliser(texte: str) -> list[str]:
    t = unicodedata.normalize("NFKC", texte).lower()
    t = t.replace("·", ".").replace("’", "'")
    return re.findall(r"[\w,.'/°³-]+", t)


def fait_present(fait: str, texte: str) -> bool:
    compact = lambda s: re.sub(r"[\s·.:]", "", unicodedata.normalize("NFKC", s).lower())  # noqa: E731
    return compact(fait) in compact(texte)


def worker(moteur: str, sortie: Path) -> None:
    import fitz

    from src.ingestion.extraction_pdf import rendre_page
    from src.ingestion.ocr import creer_ocr
    from src.inventaire import charger_inventaire

    cfg = charger_config()
    t0 = time.perf_counter()
    ocr = creer_ocr(moteur, cfg.tesseract_cmd)
    chargement = time.perf_counter() - t0
    pages, t_ocr = {}, 0.0
    for fiche in charger_inventaire(cfg.inventaire).values():
        if not fiche.est_scanne:
            continue
        with fitz.open(cfg.corpus / fiche.fichier) as doc:
            for page in doc:
                image = rendre_page(page, 300)
                t1 = time.perf_counter()
                pages[f"{fiche.document_id}_p{page.number + 1:02d}"] = ocr.lire(image)
                t_ocr += time.perf_counter() - t1
    sortie.write_text(json.dumps({"chargement_s": chargement, "ocr_s": t_ocr, "pages": pages},
                                 ensure_ascii=False), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--moteurs", default="tesseract,easyocr")
    ap.add_argument("--worker", default=None)
    ap.add_argument("--sortie-worker", default=None)
    args = ap.parse_args()
    if args.worker:
        worker(args.worker, Path(args.sortie_worker))
        return 0

    from _mesure import commande_worker, decrire_machine, executer_mesure, maj_benchmark_csv

    dossier_ref = RACINE / "eval" / "ocr_reference"
    with (dossier_ref / "faits_cles.csv").open(encoding="utf-8") as f:
        faits = list(csv.DictReader(f))
    detail, lignes = {}, []
    for moteur in args.moteurs.split(","):
        print(f"--- {moteur}")
        res, duree, memoire = executer_mesure(commande_worker(Path(__file__), moteur))
        sims, trouves = [], 0
        for cle, texte in res["pages"].items():
            fichier_ref = dossier_ref / f"{cle}.txt"
            if not fichier_ref.exists():
                continue
            ref = fichier_ref.read_text(encoding="utf-8")
            sims.append(SequenceMatcher(None, normaliser(ref), normaliser(texte), autojunk=False).ratio())
        for fait in faits:
            cle = f"{fait['document_id']}_p{int(fait['page']):02d}"
            trouves += fait_present(fait["fait"], res["pages"].get(cle, ""))
        sim = sum(sims) / len(sims) if sims else None
        detail[moteur] = {"similarite_mots": round(sim, 3) if sim is not None else None, "faits_trouves": trouves, "faits_total": len(faits),
                          "pages": len(res["pages"]), "chargement_s": round(res["chargement_s"], 1),
                          "ocr_s": round(res["ocr_s"], 1), "duree_totale_s": round(duree, 1),
                          "memoire_pic_go": round(memoire, 2), "textes": res["pages"]}
        print({k: v for k, v in detail[moteur].items() if k != "textes"})

    # Décision : meilleure qualité (faits clés, puis similarité), puis temps
    classement = sorted(detail, key=lambda m: (-detail[m]["faits_trouves"], -(detail[m]["similarite_mots"] or 0),
                                               detail[m]["duree_totale_s"]))
    machine = decrire_machine()
    for m in detail:
        d = detail[m]
        lignes.append({
            "composant": "OCR",
            "option": m,
            "qualite": f"{d['faits_trouves']}/{d['faits_total']} faits clés retrouvés"
                       + (f" ; similarité {d['similarite_mots']:.2f}" if d["similarite_mots"] is not None else ""),
            "temps": f"{d['ocr_s']:.1f} s pour {d['pages']} pages (+{d['chargement_s']:.1f} s chargement)",
            "memoire": f"{d['memoire_pic_go']:.2f} Go",
            "licence": LICENCES.get(m, "?"),
            "decision": "Retenu" if m == classement[0] else "Écarté",
            "conditions": f"{d['pages']} pages scannées du corpus, 300 dpi ; {machine}",
        })
    (RACINE / "eval" / "benchmark_ocr_detail.json").write_text(json.dumps(detail, ensure_ascii=False, indent=2),
                                                               encoding="utf-8")
    maj_benchmark_csv(RACINE / "eval" / "benchmark_outils.csv", "OCR", lignes)
    print(f"Retenu : {classement[0]} -> eval/benchmark_outils.csv mis à jour")
    return 0


if __name__ == "__main__":
    sys.exit(main())
