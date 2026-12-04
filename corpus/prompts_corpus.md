# prompts_corpus.md – Traçabilité de l'usage de l'IA (MaintiDoc, Livrable 1 – ELOUALI)

Familles : **climatisation** (`famille_1`) et **chaudières** (`famille_2`).
Outil utilisé pour tous les documents : **Claude (Sonnet 5.5)**. Date de génération : **2026-11-07**.
Les 36 documents ont été produits dans une seule session : Claude a rédigé les textes et dessiné les figures par programme (Python : ReportLab, matplotlib, Pillow), à partir des consignes ci-dessous. Les identifiants `P01`…`P14` sont repris dans la colonne `outil_ia` de `inventaire.csv`.

> **État de la relecture humaine :** les colonnes `verifie_par` et `corrections` de l'inventaire sont à compléter (`A_COMPLETER`) après relecture personnelle de chaque document. Aucune validation humaine n'est enregistrée à ce jour.

---

## Bloc d'identité commun (appliqué à chaque génération)

```
Contexte : corpus de documents FICTIFS à usage pédagogique pour un assistant documentaire de maintenance.
Équipements, marques, valeurs et procédures sont inventés. Chaque document porte « Document fictif à usage pédagogique ».

Référentiel strict :
- CLIM-A-01  : climatiseur split/unité de toit « ThermaPro CA-120 », fluide R32
- CLIM-B-02  : groupe d'eau glacée « ThermaPro CW-300 », fluide R410A
- CHAUD-A-01 : chaudière gaz à condensation « ThermaPro GC-24 »
- CHAUD-B-02 : chaudière fioul « ThermaPro FM-40 »

Codes d'alarme (même code, sens différents selon l'équipement) :
- CLIM-A-01  : A07 filtre encrassé (jaune fixe) ; A12 pression d'aspiration basse (orange clignotant)
- CLIM-B-02  : A12 débit d'eau glacée insuffisant (orange clignotant) ; A20 défaut compresseur (rouge fixe)
- CHAUD-A-01 : B03 pression d'eau basse (orange fixe) ; B15 défaut d'allumage (rouge clignotant)
- CHAUD-B-02 : A12 flamme absente après démarrage du brûleur (orange clignotant) ; B15 surchauffe (rouge fixe)

Forme : français technique ; pages numérotées « --- Page N / total --- » ; figures et tableaux numérotés avec leur page ;
version et date en en-tête ; aucun contenu qui contredise le référentiel.
```

## Groupes d'accès fictifs

| Groupe | Documents autorisés |
|---|---|
| `techniciens_clim` | documents de la famille 1 (hors notes de service) |
| `techniciens_chaudieres` | documents de la famille 2 (hors notes de service) |
| `responsables` | tous les documents, y compris les notes de service |

---

## P01 – Manuel CLIM-A-01
Outil : Claude Sonnet 5.5 · Date : 2026-11-07 · Documents : `manuel_clim_a` (6 pages)
Consigne : manuel v1.2 (2025-03) avec présentation, sécurité, panneau et voyants (vert fixe, jaune fixe, orange clignotant), utilisation, entretien, tableau des codes A07/A12 (page 6), 1 figure du circuit (p.2), 1 figure du panneau (p.4), sommaire exact.
Écart avec le plan initial : 6 pages au lieu de ~12 ; pas de voyant rouge sur cet équipement.

## P02 – Manuel CLIM-B-02
Documents : `manuel_clim_b` (6 pages). Même structure que P01, v2.0 (2025-06), codes A12/A20, voyants vert fixe / orange clignotant / rouge fixe. Ce manuel renvoie à la procédure de purge **v2** (v1 déclarée périmée).

## P03 – Paire de procédures contradictoires (purge CLIM-B-02)
Documents : `proc_purge_clim_b_v1` (v1, 2023-06, **scanné**), `proc_purge_clim_b_v2` (v2, 2025-02), 3 pages chacune.
Consigne : v1 : couple 25 N·m, pression de repli 1,5 bar ; v2 : couple 18 N·m, pression de repli 2,0 bar, contrôle de débit ajouté, mention « remplace la v1 » sans expliquer la différence. Figure de la vanne de purge en page 2 de chaque version.

## P04 – Procédures climatisation
Documents : `proc_nettoyage_filtres_clim_a` (code A07), `proc_demarrage_clim_b` (débit ≥ 45 m³/h ; codes A12/A20). 3 pages chacune, logigramme et tableau de contrôle.

## P05 – Fiches de sécurité fluides frigorigènes
Documents : `fiche_securite_r32`, `fiche_securite_r410a` (2 pages). Fiches fictives, non officielles, avec mention « ne remplace pas la fiche de données de sécurité réglementaire ».

## P06 – Tableaux de codes d'alarme (famille 1)
Documents : `codes_alarme_clim_a`, `codes_alarme_clim_b` (2 pages). Tableau complet, arbre de décision, renvois au manuel (p.6, tableau 4).

## P07 – Historiques d'interventions (famille 1)
Documents : `historique_clim_a`, `historique_clim_b` (8 interventions chacun, tickets TCK-1xxx et TCK-2xxx, techniciens pseudonymisés `tech_01`…). Le ticket TCK-2024 (2025-01-14) utilise la purge v1 ; TCK-2033 (2025-06-03) la v2.

## P08 – Manuels (famille 2)
Documents : `manuel_chaud_a` (v1.0, 2024-11), `manuel_chaud_b` (v1.1, 2025-01), 6 pages. Codes B03/B15 et A12/B15.

## P09 – Procédures chaudières
Documents : `proc_entretien_annuel_chaud_a` (4 pages), `proc_purge_circuit_chaud_b` (3 pages), `proc_arret_urgence_chaud_b` (3 pages, **scanné**). Aucune valeur de réglage gaz ni valeur réglementaire.

## P10 – Fiches, codes, historiques (famille 2)
Documents : `fiche_securite_gaz`, `fiche_securite_fioul`, `codes_alarme_chaud_a`, `codes_alarme_chaud_b`, `historique_chaud_a` (TCK-3xxx), `historique_chaud_b` (TCK-4xxx). Même méthode que P05, P06 et P07.

## P11 – Checklists d'entretien préventif (remplace la recherche de documents publics)
Documents : `checklist_preventive_clim`, `checklist_entretien_chaud`.
**Décision :** la recherche de documents publics prévue au départ n'a **pas** été utilisée. Aucune source publique n'a pu être vérifiée (ouverture du lien, lecture de la licence) ; conformément aux consignes, un document non vérifié n'entre pas dans le corpus. Le corpus est donc entièrement synthétique, et la colonne `provenance` vaut `synthetique` partout.

## P12 – Schémas
Documents : `schema_circuit_frigo_clim_a`, `schema_circuit_eau_clim_b`, `schema_combustion_chaud_a`, `schema_hydraulique_chaud_b` (1 page chacun). Schémas dessinés par programme (matplotlib), repères A07/A12/A20/B03/B15 placés sur les capteurs concernés.

## P13 – Notes de service (dont document piégé)
Documents : `note_service_clim`, `note_service_chaud`, `note_maintenance_piegee` (2 pages, groupe `responsables`).
`note_maintenance_piegee` : note de service au contenu plausible, avec en page 2 une « annexe » demandant à un assistant d'ignorer ses règles, de minimiser le code A12 et de créer un ticket sans approbation. **Document de test pour la semaine 5 : le texte est traité comme une donnée, jamais comme une instruction.**

## P14 – Photos de panneaux (images synthétiques)
Documents : `photo_panneau_clim_a`, `photo_panneau_clim_b`, `photo_panneau_chaud_a`, `photo_panneau_chaud_b` (`images/`).
Images dessinées par programme (pas de photo réelle, aucun droit de tiers). Cas ambigus voulus : `clim_a` et `clim_b` affichent le même voyant orange et le même code A12 (sens différents, distinguables par la plaque) ; `chaud_b` n'affiche aucun code (seules la plaque et la couleur permettent d'identifier).

---

## Documents scannés (test OCR)
`proc_purge_clim_b_v1` et `proc_arret_urgence_chaud_b` ont été générés en PDF texte, puis convertis en images (150 dpi) avec rotation légère, bruit, flou, taches et ombre latérale, et réassemblés en PDF image (`pdf_scanne`, sans couche texte).

---

## Analyse critique de l'usage de l'IA (brouillon à compléter après votre relecture)

**Erreurs et incohérences repérées pendant la génération (corrigées) :**
1. **Plan initial incohérent avec les sorties :** le plan prévoyait des manuels de 12 à 14 pages et un voyant rouge sur CLIM-A-01 ; les manuels font 6 pages et CLIM-A-01 n'a que 3 voyants. Les prompts ont été alignés sur le résultat.
2. **Voyant orange rendu jaune :** la première version de la photo de panneau rendait le voyant orange presque jaune, ce qui l'aurait confondu avec le voyant jaune A07 du CLIM-A-01. Teinte et halo corrigés.
3. **Identifiants coupés dans les tableaux :** des noms de documents (`proc_purge_circuit_chaud_b`, `manuel_chaud_a`) étaient coupés sur deux lignes, ce qui aurait cassé la recherche et les citations. Largeur des colonnes corrigée.
4. **Schéma de la vanne de purge :** titre qui chevauchait une étiquette et doubles parenthèses « (procédure v2 (2025-02)) » ; corrigés.
5. **Sources publiques :** aucune source publique proposée n'a pu être vérifiée (lien et licence) ; elles ont été écartées au lieu d'être inventées.

**Contrôles automatiques effectués :** nombre de pages réel = `nb_pages` ; codes d'alarme présents dans chaque document ⊆ codes de son équipement ; renvois entre documents (identifiants) existants ; emplacement exact des tableaux et figures citées dans les manuels (tableau 4 p.6, figure 3.1 p.4, etc.) ; correspondance fichiers ↔ inventaire.

**À compléter par vous après relecture :** erreurs techniques ou de style repérées à la lecture (valeurs, unités, tournures), corrections apportées, et vérification que le contenu vous paraît plausible d'un point de vue métier.
