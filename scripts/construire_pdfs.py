"""Construit le rapport et la veille en PDF (reportlab) à partir de fichiers Markdown.

    python scripts/construire_pdfs.py                # rapport + veille
    python scripts/construire_pdfs.py --sortie dossier/

- veille : docs/veille/veille_rag.md (tel quel)
- rapport : docs/rapport/rapport.md ; les balises {{...}} sont remplacées par les résultats
  réels lus dans data/rapport_ingestion.json, eval/benchmark_outils.csv,
  eval/resultats_evaluation.csv, eval/metriques_recherche.json et captures/*.png.
  Une valeur absente n'est jamais inventée : elle est remplacée par « [À COMPLÉTER : ... ] ».
Sous-ensemble Markdown pris en charge : # ## ###, paragraphes, listes « - », tableaux « | »,
images ![légende](chemin), **gras**, `code`.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

import _chemin  # noqa: F401
from reportlab.lib import colors
from reportlab.lib.enums import TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from src.config import RACINE

POLICES = [("Sans", "DejaVuSans.ttf"), ("Sans-Bold", "DejaVuSans-Bold.ttf"),
           ("Sans-Oblique", "DejaVuSans-Oblique.ttf"), ("Mono", "DejaVuSansMono.ttf")]
DOSSIERS_POLICES = ["/usr/share/fonts/truetype/dejavu", "C:/Windows/Fonts", "/Library/Fonts", "/usr/share/fonts/dejavu"]
EQUIPE = "ELOUALI"


def _dossiers_polices():
    """Dossiers système, puis celui de matplotlib (il embarque DejaVu), puis MAINTIDOC_POLICES."""
    import os

    dossiers = list(DOSSIERS_POLICES)
    if os.environ.get("MAINTIDOC_POLICES"):
        dossiers.insert(0, os.environ["MAINTIDOC_POLICES"])
    try:
        import matplotlib
        dossiers.append(str(Path(matplotlib.__file__).parent / "mpl-data" / "fonts" / "ttf"))
    except ImportError:
        pass
    return dossiers


def enregistrer_polices():
    dossiers = _dossiers_polices()
    for nom, fichier in POLICES:
        for d in dossiers:
            if (Path(d) / fichier).exists():
                pdfmetrics.registerFont(TTFont(nom, str(Path(d) / fichier)))
                break
        else:
            raise SystemExit(f"Police {fichier} introuvable. Solution : pip install matplotlib (il contient DejaVu), ou indiquer le dossier des polices dans MAINTIDOC_POLICES.")
    pdfmetrics.registerFontFamily("Sans", normal="Sans", bold="Sans-Bold", italic="Sans-Oblique", boldItalic="Sans-Bold")


def styles():
    base = dict(fontName="Sans", fontSize=9.8, leading=13.4, alignment=TA_JUSTIFY, spaceAfter=4)
    return {
        "p": ParagraphStyle("p", **base),
        "h1": ParagraphStyle("h1", fontName="Sans-Bold", fontSize=17, leading=21, spaceAfter=6, textColor=colors.HexColor("#1f3a5f")),
        "h2": ParagraphStyle("h2", fontName="Sans-Bold", fontSize=12, leading=15, spaceBefore=9, spaceAfter=4, textColor=colors.HexColor("#1f3a5f")),
        "h3": ParagraphStyle("h3", fontName="Sans-Bold", fontSize=10, leading=13, spaceBefore=6, spaceAfter=3, textColor=colors.HexColor("#2c5282")),
        "li": ParagraphStyle("li", leftIndent=12, bulletIndent=2, **base),
        "cell": ParagraphStyle("cell", fontName="Sans", fontSize=8, leading=10, alignment=0),
        "cellh": ParagraphStyle("cellh", fontName="Sans-Bold", fontSize=8, leading=10, alignment=0, textColor=colors.white),
        "cap": ParagraphStyle("cap", fontName="Sans-Oblique", fontSize=7.6, leading=9.5, alignment=1, spaceAfter=6),
    }


def inline(txt: str) -> str:
    txt = txt.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    txt = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", txt)
    txt = re.sub(r"`(.+?)`", r'<font name="Mono" size="7.6">\1</font>', txt)
    return txt


def tableau(lignes: list[str], st) -> Table:
    rows = [[c.strip() for c in l.strip().strip("|").split("|")] for l in lignes if not re.match(r"^\s*\|[\s:\-|]+\|\s*$", l)]
    n = max(len(r) for r in rows)
    rows = [r + [""] * (n - len(r)) for r in rows]
    poids = [max(6, min(40, max(len(r[i]) for r in rows))) for i in range(n)]
    largeur = A4[0] - 3.6 * cm
    cols = [largeur * p / sum(poids) for p in poids]
    data = [[Paragraph(inline(c), st["cellh" if i == 0 else "cell"]) for c in r] for i, r in enumerate(rows)]
    t = Table(data, colWidths=cols, repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f3a5f")),
                           ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f1f5f9")]),
                           ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#b8c4d0")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                           ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
    return t


def image(chemin: Path, legende: str, st, largeur_max=15.5 * cm, hauteur_max=9 * cm):
    from PIL import Image as PI

    w, h = PI.open(chemin).size
    f = min(largeur_max / w, hauteur_max / h)
    return KeepTogether([Image(str(chemin), width=w * f, height=h * f), Paragraph(inline(legende), st["cap"])])


def rendre(markdown: str, sortie: Path, titre: str, base: Path):
    st = styles()
    flux, bloc, tab = [], [], []

    def vider_para():
        if bloc:
            flux.append(Paragraph(inline(" ".join(bloc)), st["p"]))
            bloc.clear()

    def vider_tab():
        if tab:
            flux.append(tableau(tab, st))
            flux.append(Spacer(1, 6))
            tab.clear()

    for ligne in markdown.splitlines():
        s = ligne.rstrip()
        if s.startswith("|"):
            vider_para()
            tab.append(s)
            continue
        vider_tab()
        m_img = re.match(r"!\[(.*?)\]\((.*?)\)", s)
        if not s.strip():
            vider_para()
        elif s == "<<SAUT>>":
            vider_para()
            flux.append(PageBreak())
        elif m_img:
            vider_para()
            chemin = (RACINE / m_img.group(2)).resolve()
            flux.append(image(chemin, m_img.group(1), st) if chemin.exists()
                        else Paragraph(inline(f"**[À COMPLÉTER : {m_img.group(2)} introuvable ; lancer scripts/captures.py]**"), st["p"]))
        elif s.startswith("### "):
            vider_para(); flux.append(Paragraph(inline(s[4:]), st["h3"]))
        elif s.startswith("## "):
            vider_para(); flux.append(Paragraph(inline(s[3:]), st["h2"]))
        elif s.startswith("# "):
            vider_para(); flux.append(Paragraph(inline(s[2:]), st["h1"]))
        elif re.match(r"^\s*[-•] ", s):
            vider_para(); flux.append(Paragraph(inline(re.sub(r"^\s*[-•] ", "", s)), st["li"], bulletText="•"))
        else:
            bloc.append(s.strip())
    vider_para(); vider_tab()

    def pied(canvas, doc):
        canvas.saveState()
        canvas.setFont("Sans", 7.5)
        canvas.setFillColor(colors.HexColor("#555555"))
        canvas.drawString(1.8 * cm, 1.1 * cm, f"MaintiDoc · Livrable 2 · {titre}")
        canvas.drawRightString(A4[0] - 1.8 * cm, 1.1 * cm, f"{EQUIPE} · page {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(str(sortie), pagesize=A4, leftMargin=1.8 * cm, rightMargin=1.8 * cm, topMargin=1.6 * cm,
                            bottomMargin=1.8 * cm, title=f"MaintiDoc L2 – {titre}", author=EQUIPE)
    doc.build(flux, onFirstPage=pied, onLaterPages=pied)
    return doc.page


# ----------------------------------------------------------------------------- données du rapport
def a_completer(quoi: str) -> str:
    return f"**[À COMPLÉTER : {quoi}]**"


def lire_json(chemin: Path):
    return json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else None


def lire_csv(chemin: Path):
    if not chemin.exists():
        return None
    with chemin.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def md_table(entetes, lignes):
    return "\n".join(["| " + " | ".join(entetes) + " |", "|" + "---|" * len(entetes)] +
                     ["| " + " | ".join(str(c).replace("|", "/").replace("\n", " ") for c in l) + " |" for l in lignes])


def valeurs_rapport() -> dict:
    v = {}
    ing = lire_json(RACINE / "data" / "rapport_ingestion.json")
    if ing and "ingestion" in ing:
        i = ing["ingestion"]
        modeles = ing.get("modeles", {})
        v["INGESTION"] = md_table(
            ["Mesure", "Valeur"],
            [["Documents ingérés", i["documents"]], ["Éléments produits", i["elements"]],
             ["Répartition par type", ", ".join(f"{k} : {n}" for k, n in sorted(i["par_type"].items()))],
             ["Temps d'ingestion (hors modèles)", f"{i['temps_s']} s"],
             ["OCR", f"{i['ocr']['moteur']} : {i['ocr']['pages']} pages en {i['ocr']['temps_s']} s"],
             ["Anomalies d'inventaire", len(i["anomalies_inventaire"])],
             ["Machine", f"{ing['machine']['processeur']} ; {ing['machine']['systeme']}"]])
        ind = ing.get("indexation")
        v["INDEXATION"] = (md_table(["Index", "Éléments", "Temps"],
                                    [[k, d["elements"], f"{d['temps_s']} s"] for k, d in ind.items()]) +
                           f"\n\nChargement des modèles : {ing.get('chargement_modeles_s', '?')} s.") if ind else a_completer("indexation : lancer scripts/ingest.py")
        v["MODELES"] = ", ".join(modeles) if modeles else a_completer("modèles")
    else:
        for k in ("INGESTION", "INDEXATION", "MODELES"):
            v[k] = a_completer("lancer python scripts/ingest.py puis relancer construire_pdfs.py")
    b = lire_csv(RACINE / "eval" / "benchmark_outils.csv")
    v["BENCHMARK"] = (md_table(["Composant", "Option", "Qualité", "Temps", "Mémoire", "Licence", "Décision"],
                               [[r["composant"], r["option"], r["qualite"], r["temps"], r["memoire"], r["licence"], r["decision"]] for r in b])
                      if b else a_completer("benchmark OCR et encodeurs : lancer scripts/benchmark_ocr.py et scripts/benchmark_clip.py"))
    ev = lire_csv(RACINE / "eval" / "resultats_evaluation.csv")
    met = lire_json(RACINE / "eval" / "metriques_recherche.json")
    if ev and met:
        par_q = {}
        for r in ev:
            par_q.setdefault(r["question_id"], {})[r["configuration"]] = r
        lignes = []
        for q, d in par_q.items():
            t, m = d["texte"], d["multimodal"]
            lignes.append([q, t["type_question"], t["photo"], t["elements_attendus"][:48], t["rang_premier_attendu"] or "–",
                           t["attendu_dans_top5"], m["rang_premier_attendu"] or "–", m["attendu_dans_top5"]])
        v["EVAL"] = md_table(["Question", "Type", "Photo", "Attendu", "Rang texte", "Top 5 texte", "Rang texte+images", "Top 5 texte+images"], lignes)
        c = met["configurations"]
        v["METRIQUES"] = md_table(["Configuration", "Attendu dans le top 5", "Recall@5", "MRR@10"],
                                  [[c[k]["libelle"], f"{c[k]['top5_trouves']} / {met['questions_avec_attendu']}", c[k]["recall_at_5"], c[k]["mrr_at_10"]] for k in c])
        v["FUITES"] = str(met["documents_interdits_renvoyes"])
        echecs = [(q, d) for q, d in par_q.items() if d["texte"]["attendu_dans_top5"] == "non" or d["multimodal"]["attendu_dans_top5"] == "non"]
        v["ECHECS"] = (md_table(["Question", "Attendu", "Obtenu (texte seul)", "Obtenu (texte+images)"],
                                [[q, d["texte"]["elements_attendus"], d["texte"]["top5"][:120], d["multimodal"]["top5"][:120]] for q, d in echecs[:6]])

                       if echecs else "Aucune question avec élément attendu n'a échoué dans le top 5 : prendre alors les trois questions dont le rang est le plus mauvais.")
    else:
        for k in ("EVAL", "METRIQUES", "ECHECS"):
            v[k] = a_completer("lancer python scripts/evaluer_recherche.py")
        v["FUITES"] = a_completer("résultat du script d'évaluation")
    resume_tests = RACINE / "eval" / "resultat_tests.txt"
    v["TESTS"] = (resume_tests.read_text(encoding="utf-8").strip() if resume_tests.exists()
                  else a_completer("lancer « pytest tests/ > eval/resultat_tests.txt » et reporter le nombre de tests réussis"))
    v["DIFFICULTES"] = a_completer("ajouter vos propres difficultés (installation, mémoire, temps de calcul, etc.)")
    return v


def remplir(texte: str, valeurs: dict) -> str:
    return re.sub(r"\{\{(\w+)\}\}", lambda m: valeurs.get(m.group(1), a_completer(m.group(1))), texte)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sortie", default=str(RACINE / "docs"))
    args = ap.parse_args()
    enregistrer_polices()
    sortie = Path(args.sortie)
    sortie.mkdir(parents=True, exist_ok=True)
    nv = rendre((RACINE / "docs/veille/veille_rag.md").read_text(encoding="utf-8"),
                sortie / f"L2_MaintiDoc_{EQUIPE}_Veille.pdf", "Veille RAG", RACINE)
    texte = remplir((RACINE / "docs/rapport/rapport.md").read_text(encoding="utf-8"), valeurs_rapport())
    nr = rendre(texte, sortie / f"L2_MaintiDoc_{EQUIPE}_Rapport.pdf", "Rapport", RACINE)
    print(f"Veille : {nv} pages (3 à 4 attendues) · Rapport : {nr} pages (8 à 12 attendues hors annexes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())