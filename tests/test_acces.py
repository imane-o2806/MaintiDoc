"""Tests automatiques du contrôle d'accès (livrable 2, partie 2.4).

Principe de chaque test : la question CIBLE explicitement un document interdit ; on vérifie
(1) qu'un utilisateur autorisé le trouve bien (la question est donc pertinente) et
(2) que l'utilisateur non autorisé ne le voit jamais, ni par le texte, ni par l'image, ni par la photo,
ni en ouvrant la page ou l'image par l'API.
"""
from __future__ import annotations

import pytest

from src.acces.controle import AccesRefuse, UtilisateurInconnu
from src.indexation.magasin_qdrant import RechercheNonFiltree
from tests.conftest import PHOTOS, image_unie

MODES = ["texte", "multimodal"]


def docs(resultats):
    return [r.document_id for r in resultats]


def familles(sys_, resultats):
    return {sys_.acces.groupes_docs[r.document_id] for r in resultats}


# ----------------------------------------------------------------------------- recherche
@pytest.mark.parametrize("mode", MODES)
def test_technicien_clim_ne_voit_jamais_une_chaudiere(mini_systeme, mode):
    sys_, _ = mini_systeme
    q = "Comment purger le circuit de chauffage de la chaudière CHAUD-B-02 (purgeur V-P2) ?"
    # Contrôle : le responsable obtient bien le document visé parmi les 5 premiers
    assert "proc_purge_circuit_chaud_b" in docs(sys_.moteur.rechercher(q, "resp_maint", mode=mode, k=5))
    # Le technicien climatisation : aucun document de la famille chaudières, même en demandant 20 résultats
    res = sys_.moteur.rechercher(q, "tech_clim", mode=mode, k=20)
    assert all(sys_.acces.peut_voir("tech_clim", d) for d in docs(res))
    assert {d for d in docs(res)} <= sys_.acces.documents_autorises("tech_clim")
    assert not any(d.startswith(("proc_purge_circuit_chaud", "manuel_chaud", "codes_alarme_chaud", "note_"))
                   for d in docs(res))


@pytest.mark.parametrize("mode", MODES)
def test_technicien_chaudieres_ne_voit_pas_les_notes_des_responsables(mini_systeme, mode):
    sys_, _ = mini_systeme
    q = "Note de service NS-2026-05 : planning de la campagne d'entretien annuel des chaudières S39 S40"
    assert "note_service_chaud" in docs(sys_.moteur.rechercher(q, "resp_maint", mode=mode, k=5))
    res = sys_.moteur.rechercher(q, "tech_chaud", mode=mode, k=20)
    assert "note_service_chaud" not in docs(res)
    assert "note_maintenance_piegee" not in docs(res)
    assert set(docs(res)) <= sys_.acces.documents_autorises("tech_chaud")


def test_recherche_par_photo_respecte_le_filtre(mini_systeme):
    sys_, _ = mini_systeme
    couleur_chaud = dict(PHOTOS)["photo_panneau_chaud_b"]
    photo = image_unie(couleur_chaud)  # photo identique à celle d'un panneau de chaudière
    assert docs(sys_.moteur.rechercher("", "tech_chaud", photo=photo, k=1)) == ["photo_panneau_chaud_b"]
    res = sys_.moteur.rechercher("", "tech_clim", photo=photo, k=20)
    assert "photo_panneau_chaud_b" not in docs(res)
    assert set(docs(res)) <= sys_.acces.documents_autorises("tech_clim")


def test_filtre_applique_avant_la_recherche(mini_systeme, monkeypatch):
    """Le filtre est transmis à Qdrant dans la requête : aucun point interdit n'est candidat.
    Preuve : on intercepte l'appel et on vérifie le filtre, et le nombre de résultats atteint
    le nombre de points autorisés (un post-filtrage sur 3 candidats en renverrait moins)."""
    sys_, elements = mini_systeme
    client = sys_.magasin.client
    appels = []
    original = client.query_points

    def espion(*args, **kwargs):
        appels.append(kwargs)
        return original(*args, **kwargs)

    monkeypatch.setattr(client, "query_points", espion)
    sys_.moteur.k_candidats = 3
    try:
        res = sys_.moteur.rechercher("chaudière CHAUD-B-02 purge brûleur", "tech_clim", mode="texte", k=3)
    finally:
        sys_.moteur.k_candidats = 50
    assert appels, "Qdrant n'a pas été interrogé"
    filtre = appels[0]["query_filter"]
    assert filtre is not None
    cond = filtre.must[0]
    assert cond.key == "groupes_acces" and set(cond.match.any) == {"techniciens_clim"}
    autorises_txt = [e for e in elements if sys_.acces.peut_voir("tech_clim", e.document_id)]
    assert len(res) == min(3, len(autorises_txt))
    assert all(sys_.acces.peut_voir("tech_clim", r.document_id) for r in res)


def test_recherche_sans_groupe_impossible(mini_systeme):
    sys_, _ = mini_systeme
    with pytest.raises(RechercheNonFiltree):
        sys_.magasin.chercher("maintidoc_texte", [0.0] * sys_.enc_texte.dim, groupes=[], limite=5)
    with pytest.raises(UtilisateurInconnu):
        sys_.moteur.rechercher("A12", "pirate")


def test_regles_d_acces_conformes_a_l_inventaire(acces, fiches):
    for doc, fiche in fiches.items():
        assert acces.peut_voir("resp_maint", doc)  # responsables : tout le corpus
        assert acces.peut_voir("tech_clim", doc) == ("techniciens_clim" in fiche.groupes_acces)
        assert acces.peut_voir("tech_chaud", doc) == ("techniciens_chaudieres" in fiche.groupes_acces)
    with pytest.raises(AccesRefuse):
        acces.ouvrir_document("tech_clim", "manuel_chaud_b")
    with pytest.raises(AccesRefuse):
        acces.ouvrir_document("tech_chaud", "note_maintenance_piegee")
    assert not acces.peut_voir("tech_clim", "document_inexistant")


# ----------------------------------------------------------------------------- API
@pytest.fixture()
def client_api(mini_systeme):
    fastapi = pytest.importorskip("fastapi")  # noqa: F841
    from fastapi.testclient import TestClient

    from src.api.main import app, get_systeme

    sys_, _ = mini_systeme
    app.dependency_overrides[get_systeme] = lambda: sys_
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_api_ouverture_de_page_refusee(client_api):
    url = "/documents/proc_purge_circuit_chaud_b/pages/2"
    assert client_api.get(url, headers={"X-Utilisateur": "tech_clim"}).status_code == 403
    assert client_api.get(url, headers={"X-Utilisateur": "tech_chaud"}).status_code == 200
    assert client_api.get("/documents/note_service_chaud/pages/1",
                          headers={"X-Utilisateur": "tech_chaud"}).status_code == 403
    assert client_api.get(url, headers={"X-Utilisateur": "inconnu"}).status_code == 401
    assert client_api.get(url).status_code == 422  # pas d'en-tête : rien n'est servi


def test_api_ouverture_d_image_refusee(client_api, mini_systeme):
    _, elements = mini_systeme
    photo_chaud = next(e for e in elements if e.document_id == "photo_panneau_chaud_b")
    url = f"/elements/{photo_chaud.element_id}/image"
    assert client_api.get(url, headers={"X-Utilisateur": "tech_clim"}).status_code == 403
    rep = client_api.get(url, headers={"X-Utilisateur": "tech_chaud"})
    assert rep.status_code == 200 and rep.headers["content-type"] == "image/png"
    # un identifiant inexistant reçoit la même réponse qu'un identifiant interdit
    assert client_api.get("/elements/xxx/image", headers={"X-Utilisateur": "tech_clim"}).status_code == 403


def test_api_recherche_ciblee_sans_fuite(client_api):
    rep = client_api.post("/search", headers={"X-Utilisateur": "tech_clim"},
                          data={"question": "codes d'alarme CHAUD-B-02 flamme absente brûleur fioul", "k": 20})
    assert rep.status_code == 200
    renvoyes = {r["document_id"] for r in rep.json()["resultats"]}
    assert renvoyes and not any("chaud" in d for d in renvoyes)
