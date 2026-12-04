"""Stockage vectoriel Qdrant : deux collections, métadonnées en charge utile (payload).

Le filtre par groupe d'accès est passé à Qdrant DANS la requête (query_filter) :
les points d'un autre groupe ne sont jamais candidats, ils ne sont pas retirés après coup.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass

COLL_TEXTE = "maintidoc_texte"
COLL_IMAGES = "maintidoc_images"
ESPACE_UUID = uuid.UUID("6b1d5f0e-2c4a-4f7e-9a51-3d2b8c7e1a90")
CHAMPS_INDEXES = ("groupes_acces", "document_id", "famille", "type_element", "equipement_id")


class RechercheNonFiltree(RuntimeError):
    """Levée si l'on tente une recherche sans groupe d'accès : interdit par conception."""


@dataclass
class Candidat:
    element_id: str
    score: float
    payload: dict


def id_point(element_id: str) -> str:
    return str(uuid.uuid5(ESPACE_UUID, element_id))


class MagasinVecteurs:
    def __init__(self, client):
        self.client = client
        from qdrant_client import models

        self.m = models

    @classmethod
    def depuis_url(cls, url: str) -> "MagasinVecteurs":
        from qdrant_client import QdrantClient

        if url == ":memory:":
            return cls(QdrantClient(location=":memory:"))
        if url.startswith(("http://", "https://")):
            return cls(QdrantClient(url=url))
        return cls(QdrantClient(path=url))  # mode embarqué sur disque

    # ------------------------------------------------------------------ écriture
    def recreer(self, collection: str, dim: int) -> None:
        if self.client.collection_exists(collection):
            self.client.delete_collection(collection)
        self.client.create_collection(
            collection, vectors_config=self.m.VectorParams(size=dim, distance=self.m.Distance.COSINE)
        )
        for champ in CHAMPS_INDEXES:
            try:
                self.client.create_payload_index(collection, champ, field_schema=self.m.PayloadSchemaType.KEYWORD)
            except Exception:  # mode local : index de payload non nécessaire
                pass

    def inserer(self, collection: str, payloads: list[dict], vecteurs: list[list[float]], lot: int = 64) -> None:
        if len(payloads) != len(vecteurs):
            raise ValueError("payloads et vecteurs de tailles différentes")
        for i in range(0, len(payloads), lot):
            points = [
                self.m.PointStruct(id=id_point(p["element_id"]), vector=v, payload=p)
                for p, v in zip(payloads[i:i + lot], vecteurs[i:i + lot])
            ]
            self.client.upsert(collection, points=points, wait=True)

    # ------------------------------------------------------------------ lecture
    def filtre_groupes(self, groupes) -> "object":
        groupes = sorted(set(groupes or []))
        if not groupes:
            raise RechercheNonFiltree("Recherche refusée : aucun groupe d'accès")
        return self.m.Filter(must=[self.m.FieldCondition(key="groupes_acces", match=self.m.MatchAny(any=groupes))])

    def chercher(self, collection: str, vecteur: list[float], groupes, limite: int = 20) -> list[Candidat]:
        filtre = self.filtre_groupes(groupes)  # avant la recherche, jamais après
        rep = self.client.query_points(
            collection_name=collection, query=vecteur, query_filter=filtre, limit=limite, with_payload=True
        )
        return [Candidat(element_id=p.payload["element_id"], score=float(p.score), payload=p.payload) for p in rep.points]

    def compter(self, collection: str) -> int:
        if not self.client.collection_exists(collection):
            return 0
        return self.client.count(collection, exact=True).count
