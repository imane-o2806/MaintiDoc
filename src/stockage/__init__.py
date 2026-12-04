"""Stockage des originaux (MinIO) et des métadonnées (PostgreSQL), avec repli local pour les tests."""
from __future__ import annotations

from .depot import DepotLocal, DepotMinio, creer_depot  # noqa: F401
from .metadonnees import MetaLocale, MetaPostgres, creer_meta  # noqa: F401
