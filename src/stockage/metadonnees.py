"""Métadonnées des éléments (PostgreSQL imposé ; repli JSONL pour les tests)."""
from __future__ import annotations

import json
from pathlib import Path

from ..ingestion.elements import Element, ecrire_jsonl, lire_jsonl


class MetaLocale:
    def __init__(self, chemin: Path):
        self.chemin = Path(chemin)
        self._cache: dict[str, Element] | None = None

    def enregistrer(self, elements: list[Element]) -> None:
        ecrire_jsonl(elements, self.chemin)
        self._cache = {e.element_id: e for e in elements}

    def _tous(self) -> dict[str, Element]:
        if self._cache is None:
            self._cache = {e.element_id: e for e in lire_jsonl(self.chemin)} if self.chemin.exists() else {}
        return self._cache

    def element(self, element_id: str) -> Element | None:
        return self._tous().get(element_id)

    def cle_page(self, document_id: str, page: int) -> str | None:
        for e in self._tous().values():
            if e.document_id == document_id and e.page == page and e.cle_page:
                return e.cle_page
        return None


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS elements (
    element_id     TEXT PRIMARY KEY,
    document_id    TEXT NOT NULL,
    version        TEXT,
    page           INTEGER NOT NULL,
    type_element   TEXT NOT NULL,
    famille        TEXT,
    equipement_id  TEXT[],
    groupes_acces  TEXT[] NOT NULL,
    cle_image      TEXT,
    cle_page       TEXT,
    payload        JSONB NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_elements_doc_page ON elements (document_id, page);
"""


class MetaPostgres:
    def __init__(self, dsn: str):
        import psycopg

        if not dsn:
            raise RuntimeError("POSTGRES_DSN non défini (fichier .env)")
        self._psycopg = psycopg
        self.dsn = dsn
        with psycopg.connect(dsn) as cx:
            cx.execute(SCHEMA_SQL)

    def enregistrer(self, elements: list[Element]) -> None:
        with self._psycopg.connect(self.dsn) as cx:
            cx.execute("TRUNCATE elements")
            with cx.cursor() as cur:
                cur.executemany(
                    "INSERT INTO elements VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    [
                        (e.element_id, e.document_id, e.version, e.page, e.type_element, e.famille,
                         e.equipement_id, e.groupes_acces, e.cle_image, e.cle_page,
                         json.dumps(e.payload(), ensure_ascii=False))
                        for e in elements
                    ],
                )

    def element(self, element_id: str) -> Element | None:
        with self._psycopg.connect(self.dsn) as cx:
            row = cx.execute("SELECT payload FROM elements WHERE element_id = %s", (element_id,)).fetchone()
        return Element(**row[0]) if row else None

    def cle_page(self, document_id: str, page: int) -> str | None:
        with self._psycopg.connect(self.dsn) as cx:
            row = cx.execute(
                "SELECT cle_page FROM elements WHERE document_id = %s AND page = %s AND cle_page IS NOT NULL LIMIT 1",
                (document_id, page),
            ).fetchone()
        return row[0] if row else None


def creer_meta(cfg):
    if cfg.stockage == "local":
        return MetaLocale(cfg.fichier_elements)
    return MetaPostgres(cfg.postgres_dsn)
