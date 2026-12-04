"""Ajoute la racine du dépôt au chemin Python (scripts lancés par « python scripts/xxx.py »)."""
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
if str(RACINE) not in sys.path:
    sys.path.insert(0, str(RACINE))
