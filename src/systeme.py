"""Assemble les composants (contrôle d'accès, Qdrant, encodeurs, stockage) à partir de la config."""
from __future__ import annotations

from functools import cached_property

from .acces.controle import ControleAcces
from .config import Config, charger_config
from .indexation.encodeurs import creer_encodeur_image, creer_encodeur_texte
from .indexation.magasin_qdrant import MagasinVecteurs
from .recherche.moteur import MoteurRecherche
from .stockage import creer_depot, creer_meta


class Systeme:
    def __init__(self, cfg: Config | None = None, **composants):
        self.cfg = cfg or charger_config()
        # Les tests injectent ici des composants factices (encodeurs, magasin en mémoire…)
        for nom, valeur in composants.items():
            self.__dict__[nom] = valeur

    @cached_property
    def acces(self) -> ControleAcces:
        return ControleAcces.depuis_fichiers(self.cfg.utilisateurs, self.cfg.inventaire)

    @cached_property
    def magasin(self) -> MagasinVecteurs:
        return MagasinVecteurs.depuis_url(self.cfg.qdrant_url)

    @cached_property
    def enc_texte(self):
        return creer_encodeur_texte(self.cfg)

    @cached_property
    def enc_image(self):
        return creer_encodeur_image(self.cfg.modele_image, self.cfg.device, self.cfg.taille_lot)

    @cached_property
    def depot(self):
        return creer_depot(self.cfg)

    @cached_property
    def meta(self):
        return creer_meta(self.cfg)

    @cached_property
    def moteur(self) -> MoteurRecherche:
        return MoteurRecherche(self.magasin, self.enc_texte, self.enc_image, self.acces,
                               self.cfg.k_candidats, self.cfg.rrf_k)
