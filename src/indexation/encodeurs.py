"""Encodeurs texte (BGE-M3) et texte-image (compatibles CLIP, multilingues).

Encodeurs d'images comparés (benchmark obligatoire, scripts/benchmark_clip.py) :
- « clip-multilingue-st » : image = clip-ViT-B-32 (OpenAI), texte = clip-ViT-B-32-multilingual-v1
  (distillation multilingue, 50+ langues dont le français) — sentence-transformers ;
- « openclip-xlmr » : OpenCLIP xlm-roberta-base-ViT-B-32 entraîné sur LAION-5B (multilingue natif).
Les encodeurs « factices » servent uniquement aux tests automatiques (aucun modèle téléchargé).
"""
from __future__ import annotations

import hashlib
import re
from typing import Sequence

import numpy as np
from PIL import Image

INFOS_MODELES = {
    "BAAI/bge-m3": {"licence": "MIT", "dim": 1024},
    "clip-multilingue-st": {
        "licence": "Apache 2.0 (encodeur texte) / MIT (CLIP ViT-B/32)",
        "dim": 512,
        "modeles": ["sentence-transformers/clip-ViT-B-32", "sentence-transformers/clip-ViT-B-32-multilingual-v1"],
    },
    "openclip-xlmr": {
        "licence": "MIT (OpenCLIP) ; poids LAION-5B",
        "dim": 512,
        "modeles": ["open_clip xlm-roberta-base-ViT-B-32 / laion5b_s13b_b90k"],
    },
}


def _normaliser(v: np.ndarray) -> np.ndarray:
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.clip(n, 1e-12, None)


# --------------------------------------------------------------------------- texte
class EncodeurTexteST:
    """BGE-M3 (vecteurs denses, 1024 dimensions) via sentence-transformers."""

    def __init__(self, nom: str = "BAAI/bge-m3", device: str = "cpu", taille_lot: int = 8, longueur_max: int = 512):
        from sentence_transformers import SentenceTransformer

        self.nom = nom
        self.modele = SentenceTransformer(nom, device=device)
        self.modele.max_seq_length = longueur_max  # passages <= 1 200 caractères : 512 jetons suffisent
        self.taille_lot = taille_lot
        self.dim = self.modele.get_sentence_embedding_dimension()

    def encoder_passages(self, textes: Sequence[str]) -> list[list[float]]:
        v = self.modele.encode(list(textes), batch_size=self.taille_lot, normalize_embeddings=True,
                               show_progress_bar=len(textes) > 20)
        return v.tolist()

    def encoder_requete(self, texte: str) -> list[float]:
        return self.encoder_passages([texte])[0]


# --------------------------------------------------------------------------- images
class EncodeurClipMultilingueST:
    nom = "clip-multilingue-st"

    def __init__(self, device: str = "cpu", taille_lot: int = 8):
        from sentence_transformers import SentenceTransformer

        self.modele_image = SentenceTransformer("sentence-transformers/clip-ViT-B-32", device=device)
        self.modele_texte = SentenceTransformer("sentence-transformers/clip-ViT-B-32-multilingual-v1", device=device)
        self.taille_lot = taille_lot
        self.dim = 512

    def encoder_images(self, images: Sequence[Image.Image]) -> list[list[float]]:
        v = self.modele_image.encode([im.convert("RGB") for im in images], batch_size=self.taille_lot,
                                     normalize_embeddings=True, show_progress_bar=len(images) > 20)
        return v.tolist()

    def encoder_texte(self, texte: str) -> list[float]:
        return self.modele_texte.encode([texte], normalize_embeddings=True)[0].tolist()


class EncodeurOpenClipXLMR:
    nom = "openclip-xlmr"

    def __init__(self, device: str = "cpu", taille_lot: int = 8):
        import open_clip
        import torch

        self._torch = torch
        self.modele, _, self.pretraitement = open_clip.create_model_and_transforms(
            "xlm-roberta-base-ViT-B-32", pretrained="laion5b_s13b_b90k", device=device
        )
        self.modele.eval()
        self.tokenizer = open_clip.get_tokenizer("xlm-roberta-base-ViT-B-32")
        self.device = device
        self.taille_lot = taille_lot
        self.dim = 512

    def encoder_images(self, images: Sequence[Image.Image]) -> list[list[float]]:
        sorties = []
        with self._torch.no_grad():
            for i in range(0, len(images), self.taille_lot):
                lot = self._torch.stack([self.pretraitement(im.convert("RGB")) for im in images[i:i + self.taille_lot]])
                sorties.append(self.modele.encode_image(lot.to(self.device)).cpu().numpy())
        return _normaliser(np.concatenate(sorties)).tolist()

    def encoder_texte(self, texte: str) -> list[float]:
        with self._torch.no_grad():
            v = self.modele.encode_text(self.tokenizer([texte]).to(self.device)).cpu().numpy()
        return _normaliser(v)[0].tolist()


# --------------------------------------------------------------------------- tests
_MOT = re.compile(r"[\w\-]+", re.UNICODE)


def _hash_bow(texte: str, dim: int) -> np.ndarray:
    v = np.zeros(dim, dtype=np.float32)
    for mot in _MOT.findall(texte.lower()):
        h = int(hashlib.md5(mot.encode()).hexdigest(), 16)
        v[h % dim] += 1.0
    return v


class EncodeurTexteFactice:
    """Sac de mots haché : déterministe, sans modèle. Pour les tests uniquement."""

    nom = "factice-texte"

    def __init__(self, dim: int = 256):
        self.dim = dim

    def encoder_passages(self, textes):
        return _normaliser(np.stack([_hash_bow(t, self.dim) + 1e-6 for t in textes])).tolist()

    def encoder_requete(self, texte):
        return self.encoder_passages([texte])[0]


class EncodeurImageFactice:
    """Image -> histogramme de couleurs ; texte -> sac de mots. Pour les tests uniquement."""

    nom = "factice-image"

    def __init__(self, dim: int = 64):
        self.dim = dim

    def encoder_images(self, images):
        vs = []
        for im in images:
            a = np.asarray(im.convert("RGB").resize((32, 32)), dtype=np.float32).reshape(-1, 3)
            hist = np.concatenate([np.histogram(a[:, c], bins=self.dim // 4, range=(0, 255))[0] for c in range(3)])
            v = np.zeros(self.dim, dtype=np.float32)
            v[: len(hist)] = hist
            vs.append(v + 1e-6)
        return _normaliser(np.stack(vs)).tolist()

    def encoder_texte(self, texte):
        return _normaliser(_hash_bow(texte, self.dim) + 1e-6).tolist()


def creer_encodeur_texte(cfg):
    if cfg.modele_texte == "factice":
        return EncodeurTexteFactice()
    return EncodeurTexteST(cfg.modele_texte, device=cfg.device, taille_lot=cfg.taille_lot)


def creer_encodeur_image(nom: str, device: str = "cpu", taille_lot: int = 8):
    if nom == "clip-multilingue-st":
        return EncodeurClipMultilingueST(device=device, taille_lot=taille_lot)
    if nom == "openclip-xlmr":
        return EncodeurOpenClipXLMR(device=device, taille_lot=taille_lot)
    if nom == "factice":
        return EncodeurImageFactice()
    raise ValueError(f"Encodeur d'images inconnu : {nom}")
