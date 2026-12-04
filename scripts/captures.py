"""Produit les 3 captures d'écran du rapport à partir de la page Streamlit.

Prérequis : API et Streamlit lancés (voir README), puis
    pip install playwright==1.49.1 && playwright install chromium
    python scripts/captures.py --sortie captures/

Captures : recherche_texte.png, recherche_photo.png, acces_refuse.png.
(Des captures manuelles conviennent aussi : mêmes paramètres, mêmes noms de fichiers.)
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from urllib.parse import urlencode

SCENARIOS = {
    "recherche_texte": {"utilisateur": "tech_clim", "mode": "multimodal",
                        "q": "Quel est le couple de serrage du bouchon de purge V-P1 du CLIM-B-02 ?"},
    "recherche_photo": {"utilisateur": "tech_clim", "mode": "multimodal",
                        "q": "Que signifie ce voyant orange sur le groupe d'eau glacée ?",
                        "photo": "eval/photos/q02_clim_b.jpg"},
    "acces_refuse": {"utilisateur": "tech_clim", "mode": "multimodal",
                     "q": "Comment purger le circuit de chauffage de la chaudière CHAUD-B-02 ?",
                     "ouvrir": "proc_purge_circuit_chaud_b:2"},
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8501")
    ap.add_argument("--sortie", default="captures")
    args = ap.parse_args()
    from playwright.sync_api import sync_playwright

    sortie = Path(args.sortie)
    sortie.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        nav = p.chromium.launch()
        page = nav.new_page(viewport={"width": 1400, "height": 1000}, device_scale_factor=1)
        for nom, params in SCENARIOS.items():
            page.goto(f"{args.url}/?{urlencode(params)}")
            page.wait_for_selector("text=configuration", timeout=600_000)  # premier appel : chargement des modèles
            if "ouvrir" in params:
                page.wait_for_selector("text=Accès refusé", timeout=60_000)
            page.wait_for_timeout(1500)
            page.screenshot(path=str(sortie / f"{nom}.png"), full_page=True)
            print(f"capture : {sortie / (nom + '.png')}")
        nav.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
