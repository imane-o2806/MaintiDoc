"""Benchmark de l'encodeur texte-image (obligatoire) : deux modèles compatibles CLIP multilingues.

    python scripts/benchmark_clip.py      # après « python scripts/ingest.py --etapes ingestion »

Mêmes images (figures, photos et pages scannées extraites par l'ingestion), mêmes requêtes
(eval/requetes_images.csv : 20 requêtes en français, dont des requêtes par photo), même machine.
Qualité : nombre de requêtes dont une image attendue (document, page) est dans le top 5.
Le filtre d'accès n'intervient pas ici : on compare les modèles sur toutes les images.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
import time
from pathlib import Path

import _chemin  # noqa: F401

from src.config import RACINE

OPTIONS = ["clip-multilingue-st", "openclip-xlmr"]


def worker(nom: str, sortie: Path) -> None:
    import numpy as np
    from PIL import Image

    from src.config import charger_config
    from src.indexation.encodeurs import creer_encodeur_image
    from src.ingestion.elements import lire_jsonl
    from src.stockage import creer_depot

    cfg = charger_config()
    depot = creer_depot(cfg)
    visuels = [e for e in lire_jsonl(cfg.fichier_elements) if e.est_visuel]
    images = [Image.open(io.BytesIO(depot.lire(e.cle_image))).convert("RGB") for e in visuels]

    t0 = time.perf_counter()
    enc = creer_encodeur_image(nom, cfg.device, cfg.taille_lot)
    chargement = time.perf_counter() - t0
    t0 = time.perf_counter()
    M = np.array(enc.encoder_images(images))
    t_index = time.perf_counter() - t0

    with (RACINE / "eval" / "requetes_images.csv").open(encoding="utf-8") as f:
        requetes = list(csv.DictReader(f))
    resultats, t_req = [], 0.0
    for r in requetes:
        t0 = time.perf_counter()
        if r["photo"]:
            q = np.array(enc.encoder_images([Image.open(RACINE / "eval" / r["photo"]).convert("RGB")])[0])
        else:
            q = np.array(enc.encoder_texte(r["requete"]))
        t_req += time.perf_counter() - t0
        top = np.argsort(-(M @ q))[:5]
        top5 = [(visuels[i].document_id, visuels[i].page) for i in top]
        attendus = {(a.split(" p.")[0].strip(), int(a.split(" p.")[1])) for a in r["attendus"].split(";")}
        resultats.append({"id": r["requete_id"], "trouve": any(t in attendus for t in top5),
                          "top5": [f"{d} p.{p}" for d, p in top5]})
    sortie.write_text(json.dumps({"images": len(images), "chargement_s": chargement, "index_s": t_index,
                                  "requetes_s": t_req, "resultats": resultats}, ensure_ascii=False),
                      encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--options", default=",".join(OPTIONS))
    ap.add_argument("--worker", default=None)
    ap.add_argument("--sortie-worker", default=None)
    args = ap.parse_args()
    if args.worker:
        worker(args.worker, Path(args.sortie_worker))
        return 0

    from _mesure import commande_worker, decrire_machine, executer_mesure, maj_benchmark_csv
    from src.indexation.encodeurs import INFOS_MODELES

    detail = {}
    for nom in args.options.split(","):
        print(f"--- {nom}")
        res, duree, memoire = executer_mesure(commande_worker(Path(__file__), nom))
        n_ok = sum(r["trouve"] for r in res["resultats"])
        detail[nom] = {"trouves_top5": n_ok, "requetes": len(res["resultats"]), "images": res["images"],
                       "chargement_s": round(res["chargement_s"], 1), "index_s": round(res["index_s"], 1),
                       "requetes_s": round(res["requetes_s"], 1), "memoire_pic_go": round(memoire, 2),
                       "duree_totale_s": round(duree, 1), "resultats": res["resultats"]}
        print({k: v for k, v in detail[nom].items() if k != "resultats"})

    classement = sorted(detail, key=lambda n: (-detail[n]["trouves_top5"], detail[n]["index_s"]))
    machine = decrire_machine()
    lignes = [{
        "composant": "Encodeur texte-image",
        "option": f"{n} ({', '.join(INFOS_MODELES[n]['modeles'])})",
        "qualite": f"{d['trouves_top5']}/{d['requetes']} requêtes avec image attendue dans le top 5",
        "temps": f"{d['index_s']:.1f} s pour {d['images']} images (+{d['chargement_s']:.1f} s chargement)",
        "memoire": f"{d['memoire_pic_go']:.2f} Go",
        "licence": INFOS_MODELES[n]["licence"],
        "decision": "Retenu" if n == classement[0] else "Écarté",
        "conditions": f"{d['images']} images du corpus, 20 requêtes (eval/requetes_images.csv) ; {machine}",
    } for n, d in detail.items()]
    (RACINE / "eval" / "benchmark_clip_detail.json").write_text(json.dumps(detail, ensure_ascii=False, indent=2),
                                                                encoding="utf-8")
    maj_benchmark_csv(RACINE / "eval" / "benchmark_outils.csv", "Encodeur texte-image", lignes)
    print(f"Retenu : {classement[0]} -> mettez MAINTIDOC_MODELE_IMAGE={classement[0]} dans .env")
    return 0


if __name__ == "__main__":
    sys.exit(main())
