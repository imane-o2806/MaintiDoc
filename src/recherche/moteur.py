"""Recherche multimodale sur le corpus autorisé.

1. recherche textuelle (BGE-M3) dans maintidoc_texte ;
2. recherche visuelle : la question (encodeur texte CLIP) dans maintidoc_images ;
3. si une photo est fournie : la photo (encodeur image CLIP) dans maintidoc_images ;
4. fusion RRF, puis les k meilleurs (document, page, type, extrait ou miniature, score).
Chaque requête vectorielle porte le filtre de groupes (aucune recherche non filtrée possible).
"""
from __future__ import annotations

import io
from dataclasses import dataclass

from PIL import Image

from ..acces.controle import ControleAcces
from ..indexation.magasin_qdrant import COLL_IMAGES, COLL_TEXTE, MagasinVecteurs
from .fusion import rrf

MODES = ("texte", "multimodal")


@dataclass
class Resultat:
    rang: int
    element_id: str
    document_id: str
    version: str
    page: int
    type_element: str
    titre_document: str
    extrait: str
    url_miniature: str | None
    url_page: str
    score: float
    rangs: dict
    scores_bruts: dict

    def citation(self) -> str:
        return f"{self.document_id} p.{self.page}"


class MoteurRecherche:
    def __init__(self, magasin: MagasinVecteurs, enc_texte, enc_image, acces: ControleAcces,
                 k_candidats: int = 20, rrf_k: int = 60):
        self.magasin = magasin
        self.enc_texte = enc_texte
        self.enc_image = enc_image
        self.acces = acces
        self.k_candidats = k_candidats
        self.rrf_k = rrf_k

    def listes(self, question: str, groupes, photo: Image.Image | None, mode: str) -> dict:
        listes = {"texte": self.magasin.chercher(COLL_TEXTE, self.enc_texte.encoder_requete(question),
                                                 groupes, self.k_candidats)}
        if mode == "multimodal":
            if question.strip():
                listes["visuel_question"] = self.magasin.chercher(
                    COLL_IMAGES, self.enc_image.encoder_texte(question), groupes, self.k_candidats)
            if photo is not None:
                listes["visuel_photo"] = self.magasin.chercher(
                    COLL_IMAGES, self.enc_image.encoder_images([photo])[0], groupes, self.k_candidats)
        return listes

    def rechercher(self, question: str, utilisateur: str, photo=None, mode: str = "multimodal",
                   k: int = 5) -> list[Resultat]:
        if mode not in MODES:
            raise ValueError(f"mode inconnu : {mode} ({MODES})")
        groupes = self.acces.groupes(utilisateur)  # lève UtilisateurInconnu / AccesRefuse
        if isinstance(photo, (bytes, bytearray)):
            photo = Image.open(io.BytesIO(photo)).convert("RGB")
        fusion = rrf(self.listes(question, groupes, photo, mode), k=self.rrf_k)

        resultats = []
        for r in fusion:
            p = r.payload
            # Défense en profondeur : ne peut pas arriver puisque Qdrant a filtré,
            # mais un résultat interdit ne doit JAMAIS sortir d'ici.
            if not self.acces.peut_voir(utilisateur, p["document_id"]):
                raise RuntimeError(f"Fuite détectée : {p['document_id']} renvoyé à {utilisateur}")
            visuel = p["type_element"] in ("figure", "photo", "page_scannee") and p.get("cle_image")
            resultats.append(Resultat(
                rang=len(resultats) + 1,
                element_id=r.element_id,
                document_id=p["document_id"],
                version=p.get("version", ""),
                page=int(p["page"]),
                type_element=p["type_element"],
                titre_document=p.get("titre_document", ""),
                extrait=" ".join(p.get("texte", "").split())[:300],
                url_miniature=f"/elements/{r.element_id}/image" if visuel else None,
                url_page=f"/documents/{p['document_id']}/pages/{p['page']}",
                score=round(r.score, 5),
                rangs=r.rangs,
                scores_bruts=r.scores_bruts,
            ))
            if len(resultats) >= k:
                break
        return resultats
