"""Dépôt d'objets : figures, photos et rendus de pages (originaux transmis au VLM en semaine 3)."""
from __future__ import annotations

import io
from pathlib import Path


class DepotLocal:
    """Dossier local data/objets/<clé>. Utilisé par les tests et en dépannage."""

    def __init__(self, racine: Path):
        self.racine = Path(racine)

    def deposer(self, cle: str, donnees: bytes, type_mime: str = "image/png") -> str:
        chemin = self.racine / cle
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_bytes(donnees)
        return cle

    def lire(self, cle: str) -> bytes:
        chemin = (self.racine / cle).resolve()
        if self.racine.resolve() not in chemin.parents:
            raise KeyError(cle)  # empêche « ../ » dans la clé
        if not chemin.exists():
            raise KeyError(cle)
        return chemin.read_bytes()

    def existe(self, cle: str) -> bool:
        return (self.racine / cle).exists()


class DepotMinio:
    """Bucket MinIO (outil imposé par le cahier des charges)."""

    def __init__(self, endpoint: str, access_key: str, secret_key: str, bucket: str, secure: bool = False):
        from minio import Minio

        if not access_key or not secret_key:
            raise RuntimeError("MINIO_ROOT_USER / MINIO_ROOT_PASSWORD non définis (fichier .env)")
        self.client = Minio(endpoint, access_key=access_key, secret_key=secret_key, secure=secure)
        self.bucket = bucket
        if not self.client.bucket_exists(bucket):
            self.client.make_bucket(bucket)

    def deposer(self, cle: str, donnees: bytes, type_mime: str = "image/png") -> str:
        self.client.put_object(self.bucket, cle, io.BytesIO(donnees), len(donnees), content_type=type_mime)
        return cle

    def lire(self, cle: str) -> bytes:
        from minio.error import S3Error

        try:
            rep = self.client.get_object(self.bucket, cle)
        except S3Error as e:
            raise KeyError(cle) from e
        try:
            return rep.read()
        finally:
            rep.close()
            rep.release_conn()

    def existe(self, cle: str) -> bool:
        try:
            self.client.stat_object(self.bucket, cle)
            return True
        except Exception:
            return False


def creer_depot(cfg):
    if cfg.stockage == "local":
        return DepotLocal(cfg.dossier_objets)
    return DepotMinio(cfg.minio_endpoint, cfg.minio_access_key, cfg.minio_secret_key, cfg.minio_bucket)
