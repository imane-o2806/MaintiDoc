"""Page de test Streamlit (livrable 2). Lancement :
    streamlit run src/interface/app_streamlit.py

La page passe par l'API (contrôle d'accès côté serveur). Paramètres d'URL facultatifs,
utilisés par scripts/captures.py pour produire les captures du rapport :
    ?utilisateur=tech_clim&q=...&mode=multimodal&photo=eval/photos/q16.jpg&ouvrir=doc_id:page
"""
from __future__ import annotations

import os
from pathlib import Path

import httpx
import streamlit as st

RACINE = Path(__file__).resolve().parents[2]
API = os.getenv("MAINTIDOC_API_URL", "http://localhost:8000")
DOSSIER_PHOTOS_DEMO = (RACINE / "eval" / "photos").resolve()

st.set_page_config(page_title="MaintiDoc – recherche", layout="wide")
st.title("MaintiDoc – recherche multimodale (livrable 2)")
st.caption("Documents fictifs à usage pédagogique. La génération de réponse arrive en semaine 3.")

qp = st.query_params


def appel(methode: str, chemin: str, utilisateur: str, **kw):
    return httpx.request(methode, f"{API}{chemin}", headers={"X-Utilisateur": utilisateur}, timeout=300, **kw)


try:
    utilisateurs = httpx.get(f"{API}/utilisateurs", timeout=10).json()
except httpx.HTTPError:
    st.error(f"API injoignable sur {API}. Lancez : uvicorn src.api.main:app --port 8000")
    st.stop()

ids = [u["identifiant"] for u in utilisateurs]
defaut = ids.index(qp["utilisateur"]) if qp.get("utilisateur") in ids else 0
with st.sidebar:
    utilisateur = st.selectbox("Utilisateur fictif", ids, index=defaut,
                               format_func=lambda i: f"{i} ({', '.join(next(u['groupes'] for u in utilisateurs if u['identifiant'] == i))})")
    mode = st.radio("Configuration", ["multimodal", "texte"], index=0 if qp.get("mode", "multimodal") == "multimodal" else 1,
                    help="texte = BGE-M3 seul ; multimodal = texte + images fusionnés par RRF")
    k = st.slider("Nombre de résultats", 1, 10, 5)

question = st.text_input("Question", value=qp.get("q", ""))
photo_chargee = st.file_uploader("Photo (facultative)", type=["jpg", "jpeg", "png", "webp"])
photo_octets, photo_nom = None, None
if photo_chargee is not None:
    photo_octets, photo_nom = photo_chargee.getvalue(), photo_chargee.name
elif qp.get("photo"):
    chemin = (RACINE / qp["photo"]).resolve()
    if DOSSIER_PHOTOS_DEMO in chemin.parents and chemin.exists():  # démo : eval/photos uniquement
        photo_octets, photo_nom = chemin.read_bytes(), chemin.name
if photo_octets:
    st.image(photo_octets, caption=f"Photo jointe : {photo_nom}", width=260)

lancer = st.button("Rechercher", type="primary") or (qp.get("q") and "auto_fait" not in st.session_state)
if lancer and (question.strip() or photo_octets):
    st.session_state["auto_fait"] = True
    fichiers = {"photo": (photo_nom, photo_octets)} if photo_octets else None
    with st.spinner("Recherche…"):
        rep = appel("POST", "/search", utilisateur, data={"question": question, "mode": mode, "k": k}, files=fichiers)
    if rep.status_code != 200:
        st.error(f"Erreur {rep.status_code} : {rep.text}")
    else:
        corps = rep.json()
        st.write(f"**{utilisateur}** · groupes : `{', '.join(corps['groupes'])}` · configuration : `{corps['mode']}`"
                 f"{' · avec photo' if corps['photo_fournie'] else ''}")
        if corps["message"]:
            st.warning(corps["message"])
        for r in corps["resultats"]:
            with st.container(border=True):
                gauche, droite = st.columns([1, 4])
                with gauche:
                    if r["url_miniature"]:
                        img = appel("GET", r["url_miniature"], utilisateur)
                        if img.status_code == 200:
                            st.image(img.content, use_container_width=True)
                    else:
                        st.markdown(f"### {r['rang']}")
                with droite:
                    st.markdown(f"**{r['rang']}. {r['document_id']}** · page {r['page']} · `{r['type_element']}` "
                                f"· score RRF {r['score']:.4f}")
                    st.caption(f"{r['titre_document']} ({r['version']}) · rangs : {r['rangs']}")
                    st.write(r["extrait"])

st.divider()
st.subheader("Ouvrir une page (contrôle d'accès)")
cible = qp.get("ouvrir", "")
c1, c2 = st.columns(2)
doc = c1.text_input("document_id", value=cible.split(":")[0] if cible else "")
page = c2.number_input("page", min_value=1, value=int(cible.split(":")[1]) if ":" in cible else 1)
if st.button("Ouvrir la page") or (cible and "ouvrir_fait" not in st.session_state):
    st.session_state["ouvrir_fait"] = True
    rep = appel("GET", f"/documents/{doc}/pages/{int(page)}", utilisateur)
    if rep.status_code == 200:
        st.image(rep.content, caption=f"{doc} – page {int(page)}", width=520)
    elif rep.status_code == 403:
        st.error(f"⛔ Accès refusé : {utilisateur} n'a pas les droits sur « {doc} » (HTTP 403).")
    else:
        st.warning(f"HTTP {rep.status_code} : {rep.text}")
