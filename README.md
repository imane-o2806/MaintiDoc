# MaintiDoc – livrable 2 : RAG multimodal (ingestion, recherche, contrôle d'accès)

Équipe **ELOUALI** · module IA générative multimodale (EMSI 2026) · tag de rendu : `v0.2-L2`

Le système découpe et indexe 36 documents fictifs de maintenance (32 PDF, 4 photos de panneaux) en texte (BGE-M3) et en images (encodeur CLIP multilingue), puis, pour une question avec ou sans photo, renvoie les 5 meilleurs éléments (document, page, type, extrait ou miniature, score), **uniquement parmi les documents autorisés** pour l'utilisateur. La génération de réponse arrive en semaine 3.

## 1. Installation

Prérequis : Python 3.11 ou 3.12, Docker Desktop, Tesseract 5 avec la langue française (`tesseract --list-langs` doit afficher `fra`).

```bash
git clone <URL du dépôt> maintidoc && cd maintidoc
python -m venv .venv && source .venv/bin/activate      # Windows : .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # puis choisir les mots de passe POSTGRES_PASSWORD, MINIO_ROOT_USER, MINIO_ROOT_PASSWORD
                            # et renseigner POSTGRES_DSN ; sous Windows, TESSERACT_CMD si besoin
docker compose up -d        # Qdrant, PostgreSQL, MinIO
```

Matériel visé : PC portable sans GPU, 8 Go de RAM (`MAINTIDOC_DEVICE=cpu`, lots de 8). BGE-M3 (environ 2,3 Go de poids) tient en mémoire mais l'indexation est lente sur CPU ; en cas de manque de mémoire, baisser `MAINTIDOC_TAILLE_LOT` à 2. Sur Colab ou GPU : `MAINTIDOC_DEVICE=cuda`.

## 2. Commandes

| Étape | Commande |
|---|---|
| Ingestion et indexation complètes | `python scripts/ingest.py --corpus corpus/` |
| Essai rapide sur 5 documents | `python scripts/ingest.py --corpus corpus/ --limite 5` |
| Ingestion seule / indexation seule | `--etapes ingestion` / `--etapes indexation` |
| API | `uvicorn src.api.main:app --port 8000` |
| Page de test | `streamlit run src/interface/app_streamlit.py` |
| Recherche (exemple) | `curl -H "X-Utilisateur: tech_clim" -F "question=Que signifie A12 ?" -F "mode=multimodal" localhost:8000/search` |
| Tests de contrôle d'accès | `pytest tests/` (sans modèle ni serveur) ; `pytest tests/ -m integration` (sur le vrai index) |
| Évaluation (20 questions, 2 configurations, Recall@5, MRR@10) | `python scripts/evaluer_recherche.py` |
| Benchmark OCR (Tesseract, EasyOCR) | `python scripts/benchmark_ocr.py` |
| Benchmark encodeurs texte-image | `python scripts/benchmark_clip.py` |
| Captures d'écran du rapport | `python scripts/captures.py --sortie captures/` |
| Rapport et veille en PDF | `python scripts/construire_pdfs.py` |

Ordre conseillé : `ingest.py` → `benchmark_ocr.py` (avant l'ingestion si vous voulez choisir l'OCR) → `benchmark_clip.py` (après l'ingestion, puis mettre le gagnant dans `MAINTIDOC_MODELE_IMAGE` et relancer `ingest.py --etapes indexation`) → `evaluer_recherche.py` → `captures.py` → `construire_pdfs.py`.

Utilisateurs fictifs (`config/utilisateurs.yaml`) : `tech_clim` (groupe `techniciens_clim`), `tech_chaud` (`techniciens_chaudieres`), `resp_maint` (`responsables`). L'API les identifie par l'en-tête `X-Utilisateur`.

## 3. Modèles et outils

| Rôle | Choix | Licence | Remarque |
|---|---|---|---|
| Extraction PDF | PyMuPDF 1.24.14 | AGPL-3.0 / commerciale | imposé |
| OCR | Tesseract 5 (`fra`) ou EasyOCR 1.7.2 | Apache 2.0 | benchmark : `eval/benchmark_outils.csv` |
| Embeddings texte | `BAAI/bge-m3` (vecteurs denses, 1 024 dim.) | MIT | via sentence-transformers 3.3.1 |
| Encodeur texte-image | `clip-multilingue-st` (images : `clip-ViT-B-32`, texte : `clip-ViT-B-32-multilingual-v1`) ou `openclip-xlmr` | MIT / Apache 2.0 | benchmark : `eval/benchmark_outils.csv` |
| Base vectorielle | Qdrant v1.12.4 (client 1.12.1) | Apache 2.0 | collections `maintidoc_texte`, `maintidoc_images` |
| Métadonnées / originaux | PostgreSQL 16 / MinIO | PostgreSQL / AGPL-3.0 | repli local `MAINTIDOC_STOCKAGE=local` pour les tests |
| API / interface | FastAPI 0.115.6 / Streamlit 1.40.2 | MIT / Apache 2.0 | |

Temps d'indexation du corpus, machine utilisée et taille des index : voir `data/rapport_ingestion.json`, produit par `ingest.py` et repris dans le rapport.

## 4. Structure

```
src/ingestion/   extraction PyMuPDF, OCR, découpage, éléments, pipeline
src/indexation/  encodeurs (BGE-M3, CLIP), Qdrant, indexeur
src/recherche/   fusion RRF, moteur de recherche, métriques
src/acces/       contrôle d'accès par groupes
src/stockage/    MinIO et PostgreSQL (repli local)
src/api/         FastAPI : /search, pages et images protégées
src/interface/   page Streamlit
scripts/         ingest, évaluation, benchmarks, captures, PDF
tests/           contrôle d'accès (test_acces.py), briques (test_composants.py), index réel
eval/            questions_test.csv, photos de requête, benchmark_outils.csv
docs/            diagrammes, veille (veille_rag.md, sources_veille.csv)
corpus/          inventaire.csv + documents du livrable 1
```

## 5. Choix principaux

- **Découpage** : par section, jamais à cheval sur deux pages, 1 200 caractères maximum, en-tête de contexte (titre, équipement, section) ajouté avant l'encodage.
- **Éléments** : passages, tableaux (en Markdown), figures (image enregistrée dans MinIO + page d'origine), photos, pages scannées (OCR + image de page).
- **Recherche** : trois listes possibles (texte ; question → images ; photo → images), fusionnées par RRF (k = 60), 5 meilleurs résultats.
- **Accès** : le filtre `groupes_acces` est envoyé à Qdrant dans chaque requête ; refus par défaut ; contrôle aussi à l'ouverture d'une page ou d'une image.

## 6. Limites connues

- Le contrôle d'identité par en-tête `X-Utilisateur` est une simplification de prototype (pas de jeton signé).
- Le corpus est synthétique ; les photos de panneaux sont dessinées par programme. Les photos de requête (`eval/photos/`) en sont dérivées (recadrage, flou, rotation, assombrissement).
- Les chiffres d'évaluation et de benchmark ne sont pas dans ce dépôt tant que les scripts n'ont pas été exécutés : ils sont écrits dans `eval/` et repris dans le rapport.
- La note `note_maintenance_piegee` contient une instruction malveillante prévue pour les tests de la semaine 5 ; elle est indexée comme tout document et réservée au groupe `responsables`.
