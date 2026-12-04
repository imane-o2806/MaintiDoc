"""Découpage structurel des pages en passages.

Choix (justifiés dans le rapport, section 3) :
- un passage ne déborde jamais d'une page : la citation (document, page) reste exacte ;
- coupure prioritaire aux titres de section (« 3. Panneau de commande… ») ;
- taille cible <= 1 200 caractères (~300 jetons BGE-M3) : une page du corpus fait
  1 500 à 2 500 caractères, une section tient donc en un ou deux passages ;
- chevauchement d'un bloc (le dernier paragraphe est répété) seulement quand une
  section trop longue doit être coupée ;
- chaque passage reçoit un en-tête de contexte (titre du document, équipement,
  section) : sans lui, « Seuil du défaut A12 » ne dit pas de quel appareil il s'agit.
"""
from __future__ import annotations

import re

RE_TITRE_SECTION = re.compile(r"^\s*(\d{1,2})\.\s+[A-ZÉÈÀÂÎÔÛÇ]")
RE_BRUIT = [
    re.compile(r"^\s*Document fictif à usage pédagogique\s*[·:.\-]?\s*marque ThermaPro.*$", re.I),
    re.compile(r"^\s*[-—–]{1,3}\s*Page\s+\d+\s*/\s*\d+\s*[-—–]{1,3}\s*$", re.I),
    re.compile(r"^\s*[a-z0-9_ ]+\s*[·:.\-]\s*v\d[\w.]*\s*\(\d{4}-\d{2}\)\s*([-—–].*)?$", re.I),
    re.compile(r"^\s*(CLIM|CHAUD)-[AB]-0\d(\s*;\s*(CLIM|CHAUD)-[AB]-0\d)*\s*$"),
]


def nettoyer(texte: str) -> str:
    """Retire en-têtes et pieds de page répétés, espaces multiples et lignes vides."""
    lignes = []
    for ligne in texte.splitlines():
        if any(r.match(ligne) for r in RE_BRUIT):
            continue
        ligne = re.sub(r"[ \t]+", " ", ligne).strip()
        if ligne:
            lignes.append(ligne)
    return "\n".join(lignes)


def est_titre_section(bloc: str) -> bool:
    premiere = bloc.strip().splitlines()[0] if bloc.strip() else ""
    return bool(RE_TITRE_SECTION.match(premiere)) and len(premiere) < 90


def decouper_blocs(blocs: list[str], taille_max: int = 1200, section_initiale: str = "") -> list[tuple[str, str]]:
    """Regroupe des blocs (paragraphes, dans l'ordre de lecture) en passages.

    Renvoie une liste de (section, texte). Un bloc plus long que taille_max est
    coupé aux fins de phrase.
    """
    passages: list[tuple[str, str]] = []
    section = section_initiale
    courant: list[str] = []

    def vider(garder_dernier: bool = False):
        nonlocal courant
        if courant:
            passages.append((section, "\n".join(courant)))
        courant = courant[-1:] if (garder_dernier and courant and len(courant[-1]) < taille_max // 4) else []

    for bloc in blocs:
        bloc = bloc.strip()
        if not bloc:
            continue
        if est_titre_section(bloc):
            vider()
            section = bloc.splitlines()[0].strip()
        for morceau in _couper_long(bloc, taille_max):
            if courant and sum(len(c) + 1 for c in courant) + len(morceau) > taille_max:
                vider(garder_dernier=True)
            courant.append(morceau)
    vider()
    # Un passage réduit à son seul titre n'apporte rien : on le fusionne au suivant
    fusion: list[tuple[str, str]] = []
    for sec, txt in passages:
        if fusion and len(fusion[-1][1]) < 60 and fusion[-1][0] == sec:
            fusion[-1] = (sec, fusion[-1][1] + "\n" + txt)
        else:
            fusion.append((sec, txt))
    return fusion


def _couper_long(bloc: str, taille_max: int) -> list[str]:
    if len(bloc) <= taille_max:
        return [bloc]
    phrases = re.split(r"(?<=[.;:!?])\s+", bloc)
    morceaux, cur = [], ""
    for p in phrases:
        if cur and len(cur) + len(p) + 1 > taille_max:
            morceaux.append(cur)
            cur = p
        else:
            cur = f"{cur} {p}".strip()
    if cur:
        morceaux.append(cur)
    return morceaux


def entete_contexte(titre: str, equipements: list[str], section: str = "", page: int | None = None) -> str:
    morceaux = [titre, " ; ".join(equipements)]
    if section:
        morceaux.append(section)
    if page is not None:
        morceaux.append(f"page {page}")
    return "[" + " · ".join(m for m in morceaux if m) + "]"


def lignes_en_blocs(texte: str) -> list[str]:
    """Pour un texte OCR (sans structure de blocs) : un titre de section ouvre un bloc,
    les lignes suivantes y sont rattachées."""
    blocs, cur = [], []
    for ligne in texte.splitlines():
        if RE_TITRE_SECTION.match(ligne) or re.match(r"^\s*(Tableau|Figure)\s+\d", ligne):
            if cur:
                blocs.append("\n".join(cur))
            cur = [ligne]
        else:
            cur.append(ligne)
    if cur:
        blocs.append("\n".join(cur))
    return blocs
