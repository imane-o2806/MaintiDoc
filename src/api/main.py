"""API FastAPI de MaintiDoc (livrable 2 : recherche et accès protégé aux originaux).

Lancement : uvicorn src.api.main:app --port 8000

Identification : en-tête « X-Utilisateur » (utilisateurs fictifs de config/utilisateurs.yaml).
C'est une simplification de prototype : une vraie authentification (jeton signé) est prévue
plus tard ; le contrôle d'accès, lui, est complet dès maintenant.
"""
from __future__ import annotations

from dataclasses import asdict
from functools import lru_cache

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import Response

from ..acces.controle import AccesRefuse, UtilisateurInconnu
from ..systeme import Systeme

app = FastAPI(title="MaintiDoc API", version="0.2.0")
TYPES_MIME = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp"}


@lru_cache(maxsize=1)
def get_systeme() -> Systeme:
    return Systeme()


def utilisateur_courant(x_utilisateur: str = Header(..., alias="X-Utilisateur"),
                        sys: Systeme = Depends(get_systeme)) -> str:
    try:
        sys.acces.groupes(x_utilisateur)
    except UtilisateurInconnu:
        raise HTTPException(401, "Utilisateur inconnu")
    except AccesRefuse as e:
        raise HTTPException(403, str(e))
    return x_utilisateur


def _mime(cle: str) -> str:
    return TYPES_MIME.get(cle.rsplit(".", 1)[-1].lower(), "application/octet-stream")


@app.get("/sante")
def sante():
    return {"statut": "ok"}


@app.get("/utilisateurs")
def utilisateurs(sys: Systeme = Depends(get_systeme)):
    return [{"identifiant": u.identifiant, "nom": u.nom, "groupes": sorted(u.groupes)}
            for u in sys.acces.utilisateurs.values()]


@app.post("/search")
def search(question: str = Form(""), mode: str = Form("multimodal"), k: int = Form(5),
           photo: UploadFile | None = File(None),
           utilisateur: str = Depends(utilisateur_courant), sys: Systeme = Depends(get_systeme)):
    # Fonction synchrone : FastAPI l'exécute dans un fil séparé (les encodeurs sont bloquants)
    if not question.strip() and photo is None:
        raise HTTPException(422, "Question ou photo obligatoire")
    if mode not in ("texte", "multimodal"):
        raise HTTPException(422, "mode = texte | multimodal")
    donnees_photo = photo.file.read() if photo is not None else None
    resultats = sys.moteur.rechercher(question, utilisateur, photo=donnees_photo or None, mode=mode,
                                      k=max(1, min(k, 20)))
    return {
        "utilisateur": utilisateur,
        "groupes": sorted(sys.acces.groupes(utilisateur)),
        "mode": mode,
        "photo_fournie": bool(donnees_photo),
        "resultats": [asdict(r) for r in resultats],
        "message": None if resultats else "Aucun élément pertinent parmi les documents autorisés.",
    }


@app.get("/documents/{document_id}/pages/{page}")
def ouvrir_page(document_id: str, page: int, utilisateur: str = Depends(utilisateur_courant),
                sys: Systeme = Depends(get_systeme)):
    try:
        sys.acces.ouvrir_document(utilisateur, document_id)  # contrôle AVANT toute lecture
    except AccesRefuse:
        raise HTTPException(403, "Accès refusé à ce document")
    cle = sys.meta.cle_page(document_id, page)
    if not cle:
        raise HTTPException(404, "Page introuvable")
    return Response(sys.depot.lire(cle), media_type=_mime(cle))


@app.get("/elements/{element_id}/image")
def ouvrir_image(element_id: str, utilisateur: str = Depends(utilisateur_courant),
                 sys: Systeme = Depends(get_systeme)):
    el = sys.meta.element(element_id)
    # Même réponse pour « inexistant » et « interdit » : on ne révèle pas ce qui existe.
    if el is None or not sys.acces.peut_voir(utilisateur, el.document_id):
        raise HTTPException(403, "Accès refusé à cet élément")
    if not el.cle_image:
        raise HTTPException(404, "Cet élément n'a pas d'image")
    return Response(sys.depot.lire(el.cle_image), media_type=_mime(el.cle_image))
