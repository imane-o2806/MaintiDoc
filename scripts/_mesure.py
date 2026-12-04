"""Outils communs aux benchmarks : processus isolé, mémoire de pointe, mise à jour du CSV."""
from __future__ import annotations

import csv
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import psutil

COLONNES_BENCH = ["composant", "option", "qualite", "temps", "memoire", "licence", "decision", "conditions"]


def executer_mesure(commande: list[str], intervalle: float = 0.1) -> tuple[dict, float, float]:
    """Lance un sous-processus qui écrit son résultat JSON dans un fichier ;
    renvoie (résultat, durée totale en s, mémoire de pointe en Go, enfants compris)."""
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tmp:
        sortie = Path(tmp.name)
    t0 = time.perf_counter()
    proc = subprocess.Popen(commande + ["--sortie-worker", str(sortie)])
    p = psutil.Process(proc.pid)
    pic = 0
    while proc.poll() is None:
        try:
            rss = p.memory_info().rss + sum(c.memory_info().rss for c in p.children(recursive=True))
            pic = max(pic, rss)
        except psutil.Error:
            pass
        time.sleep(intervalle)
    duree = time.perf_counter() - t0
    if proc.returncode != 0:
        raise RuntimeError(f"Échec du worker : {' '.join(commande)}")
    resultat = json.loads(sortie.read_text(encoding="utf-8"))
    sortie.unlink(missing_ok=True)
    return resultat, duree, pic / 1024 ** 3


def commande_worker(script: Path, *args: str) -> list[str]:
    return [sys.executable, str(script), "--worker", *args]


def maj_benchmark_csv(chemin: Path, composant: str, lignes: list[dict]) -> None:
    """Remplace les lignes du composant donné, conserve les autres."""
    existantes = []
    if chemin.exists():
        with chemin.open(encoding="utf-8-sig", newline="") as f:
            existantes = [l for l in csv.DictReader(f) if l["composant"] != composant]
    with chemin.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLONNES_BENCH)
        w.writeheader()
        for l in existantes + lignes:
            w.writerow({c: l.get(c, "") for c in COLONNES_BENCH})


def decrire_machine() -> str:
    import platform

    return (f"{platform.processor() or platform.machine()} · {psutil.cpu_count(logical=True)} threads · "
            f"{psutil.virtual_memory().total / 1024 ** 3:.1f} Go RAM · {platform.system()} {platform.release()}")
