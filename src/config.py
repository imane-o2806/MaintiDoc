"""Configuration centralisée, lue dans les variables d'environnement (fichier .env).

Aucune valeur secrète n'a de valeur par défaut ici : les mots de passe viennent
uniquement de l'environnement local (voir .env.example).
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]

try:  # python-dotenv est facultatif
    from dotenv import load_dotenv

    load_dotenv(RACINE / ".env")
except ImportError:  # pragma: no cover
    pass


def _env(cle: str, defaut: str = "") -> str:
    return os.getenv(cle, defaut)


@dataclass
class Config:
    # Dossiers
    corpus: Path = field(default_factory=lambda: RACINE / _env("MAINTIDOC_CORPUS", "corpus"))
    donnees: Path = field(default_factory=lambda: RACINE / _env("MAINTIDOC_DONNEES", "data"))
    utilisateurs: Path = field(
        default_factory=lambda: RACINE / _env("MAINTIDOC_UTILISATEURS", "config/utilisateurs.yaml")
    )

    # Modèles (petits modèles CPU par défaut, cf. README « matériel »)
    modele_texte: str = field(default_factory=lambda: _env("MAINTIDOC_MODELE_TEXTE", "BAAI/bge-m3"))
    modele_image: str = field(default_factory=lambda: _env("MAINTIDOC_MODELE_IMAGE", "clip-multilingue-st"))
    device: str = field(default_factory=lambda: _env("MAINTIDOC_DEVICE", "cpu"))
    taille_lot: int = field(default_factory=lambda: int(_env("MAINTIDOC_TAILLE_LOT", "8")))

    # OCR
    ocr_moteur: str = field(default_factory=lambda: _env("MAINTIDOC_OCR", "tesseract"))
    tesseract_cmd: str = field(default_factory=lambda: _env("TESSERACT_CMD", ""))
    ocr_dpi: int = field(default_factory=lambda: int(_env("MAINTIDOC_OCR_DPI", "300")))

    # Découpage
    taille_passage: int = field(default_factory=lambda: int(_env("MAINTIDOC_TAILLE_PASSAGE", "1200")))

    # Recherche
    k_candidats: int = field(default_factory=lambda: int(_env("MAINTIDOC_K_CANDIDATS", "20")))
    rrf_k: int = field(default_factory=lambda: int(_env("MAINTIDOC_RRF_K", "60")))

    # Qdrant : URL du serveur Docker, ou ":memory:" / chemin local pour les tests
    qdrant_url: str = field(default_factory=lambda: _env("QDRANT_URL", "http://localhost:6333"))

    # Stockage : "serveurs" (PostgreSQL + MinIO, imposés) ou "local" (tests, dépannage)
    stockage: str = field(default_factory=lambda: _env("MAINTIDOC_STOCKAGE", "serveurs"))
    postgres_dsn: str = field(default_factory=lambda: _env("POSTGRES_DSN", ""))
    minio_endpoint: str = field(default_factory=lambda: _env("MINIO_ENDPOINT", "localhost:9000"))
    minio_access_key: str = field(default_factory=lambda: _env("MINIO_ROOT_USER", ""))
    minio_secret_key: str = field(default_factory=lambda: _env("MINIO_ROOT_PASSWORD", ""))
    minio_bucket: str = field(default_factory=lambda: _env("MINIO_BUCKET", "maintidoc"))

    # API (utilisée par l'interface Streamlit)
    api_url: str = field(default_factory=lambda: _env("MAINTIDOC_API_URL", "http://localhost:8000"))

    @property
    def inventaire(self) -> Path:
        return self.corpus / "inventaire.csv"

    @property
    def fichier_elements(self) -> Path:
        return self.donnees / "elements.jsonl"

    @property
    def dossier_objets(self) -> Path:
        return self.donnees / "objets"


def charger_config(**surcharges) -> Config:
    cfg = Config()
    for cle, valeur in surcharges.items():
        setattr(cfg, cle, valeur)
    return cfg
