# Veille sur les bonnes pratiques RAG – MaintiDoc (livrable 2)

Équipe ELOUALI · module IA générative multimodale, EMSI 2026 · veille menée le 2 décembre 2026

## 1. Méthode

Nous nous sommes posé cinq questions, toutes tirées de choix à faire pour le livrable 2 : comment découper des manuels organisés en sections et en tableaux ? faut-il combiner mots-clés et embeddings, et comment fusionner les listes ? comment retrouver une figure à partir d'une question en français ou d'une photo ? où appliquer le filtre d'accès ? comment mesurer la qualité de la recherche ?

Outils : moteur de recherche web, documentation officielle des outils retenus (Qdrant, PyMuPDF, Sentence Transformers), pages arXiv et un assistant IA pour proposer des pistes. Seules les sources ouvertes et lues figurent dans la liste (11 sources, dont 8 sources primaires). Toute information que nous n'avons pas retrouvée dans une source ouverte est signalée comme telle. Période : 2 décembre 2026. Les sources ont été ouvertes par l'assistant IA pendant la rédaction ; l'étudiante doit les rouvrir pour confirmer (colonne verifie_par de sources_veille.csv).

## 2. Fiches thématiques

### Fiche 1 – Découpage des documents

**Problème.** Un passage trop long noie l'information utile dans un seul vecteur ; un passage trop court perd son contexte (« Seuil du défaut A12 » ne dit pas de quel appareil il s'agit).

**Approches courantes.** Blocs de taille fixe avec chevauchement ; découpage selon la structure (titres, tableaux, figures) ; ajout au passage d'un court contexte explicatif avant l'encodage. La documentation de PyMuPDF montre que l'on peut extraire séparément les blocs de texte, les tableaux (find_tables) et les images d'une page [S10]. Anthropic décrit la technique du contexte ajouté à chaque passage avant l'embedding, et indique qu'elle réduit de 35 % les échecs de recherche dans ses tests (5,7 % à 3,7 % sur le top 20) ; l'article ne recommande ni taille ni chevauchement précis, et précise que ces réglages influencent les résultats [S11].

**Avantages et limites.** La structure respecte le sens et permet de citer la page exacte, mais elle suppose des documents bien structurés. Le contexte ajouté coûte peu quand il est écrit par règle plutôt que généré par un modèle ; la génération par modèle [S11] n'a pas été testée ici.

**Pour MaintiDoc.** Découpage par section sans jamais traverser une page (citation exacte), tableaux et figures comme éléments à part, taille cible de 1 200 caractères (environ 300 jetons ; une page du corpus en compte 1 500 à 2 500), un bloc de chevauchement seulement quand une section longue est coupée. Chaque passage reçoit un en-tête fabriqué par règle (titre du document, équipement, section) : c'est l'idée de [S11] sans appel à un modèle. Aucune source ouverte ne justifie la valeur de 1 200 caractères : elle vient de la mesure du corpus et sera réévaluée en semaine 5.

### Fiche 2 – Recherche hybride et fusion

**Problème.** Les embeddings captent le sens mais manquent parfois les identifiants exacts (A12, V-P1, TCK-2033) ; les mots-clés font l'inverse. Il faut aussi fusionner des listes dont les scores ne sont pas comparables.

**Approches courantes.** Vecteurs denses seuls ; denses + creux (BM25, vecteurs lexicaux) ; fusion par rangs (RRF) plutôt que par scores. M3-Embedding produit dans un même modèle des vecteurs denses, creux et multi-vecteurs, pour plus de cent langues et des entrées jusqu'à 8 192 jetons [S3]. Qdrant documente les requêtes en plusieurs étapes avec « prefetch » et la fusion RRF, avec une constante k réglable [S2]. L'article fondateur de la RRF donne score(d) = somme de 1/(k + rang), avec k = 60 [S9]. Anthropic rapporte que BM25 combiné aux embeddings contextualisés réduit les échecs de 49 % (5,7 % à 2,9 %) [S11].

**Avantages et limites.** La RRF ne demande aucune calibration des scores. Elle ignore l'écart de score entre deux résultats, et l'amélioration rapportée dans [S11] a été mesurée sur d'autres corpus que le nôtre.

**Pour MaintiDoc.** Nous appliquons la RRF (k = 60) pour fusionner la liste textuelle et les listes visuelles (src/recherche/fusion.py). La recherche hybride mots-clés + embeddings est reportée à la semaine 5 : les codes d'alarme sont courts et identiques d'un équipement à l'autre (A12), donc le gain est incertain et doit se mesurer sur nos 20 questions avant d'ajouter une brique.

### Fiche 3 – Recherche multimodale

**Problème.** Une question en français doit retrouver une figure ou un panneau, et une photo prise sur le terrain doit retrouver la page qui explique son voyant.

**Approches courantes.** (a) Un encodeur texte-image de type CLIP, qui place images et textes dans le même espace [S5]. (b) Décrire chaque image par un modèle puis indexer la description. (c) Indexer directement les images de pages avec un modèle vision-langage : ColPali encode les pages en images et, selon ses auteurs, dépasse les chaînes qui passent par l'extraction de texte tout en étant plus simple et plus rapide [S4].

**Avantages et limites.** Pour (a), le modèle clip-ViT-B-32 encode les images et un encodeur texte multilingue aligné (plus de 50 langues dont le français, licence Apache 2.0) encode les questions [S6]. CLIP reconnaît mal un code lu sur un afficheur : l'identification fine d'un équipement doit venir du texte. Pour (c), nous n'avons pas mesuré le coût mémoire ni la vitesse sur un ordinateur sans GPU.

**Pour MaintiDoc.** Option (a), avec deux encodeurs comparés (benchmark_outils.csv). Le texte de la page (légende, OCR, description de la photo) reste indexé à côté, et la RRF combine les deux signaux. ColPali est écarté pour ce livrable faute de mesure possible sur notre matériel, et à réévaluer plus tard.

### Fiche 4 – Métadonnées et contrôle d'accès

**Problème.** Un assistant qui retrouve un document interdit, même sans le citer, fuit des informations.

**Approches courantes.** Filtrer après la recherche (on retire les résultats interdits) ou pendant la recherche (le filtre fait partie de la requête). Qdrant explique que le post-filtrage « donne moins de résultats que demandé » quand beaucoup de candidats sont éliminés, et qu'il filtre pendant le parcours de l'index grâce à un index HNSW filtrable [S1]. OWASP classe les contrôles d'accès insuffisants parmi les faiblesses des bases vectorielles : dans une base partagée entre groupes, des embeddings d'un groupe peuvent être renvoyés à un autre, et la mesure recommandée est un stockage vectoriel qui tient compte des permissions [S8].

**Avantages et limites.** Le filtre dans la requête garantit qu'un document interdit n'est jamais candidat. Il suppose que les groupes de chaque élément soient fiables et copiés de l'inventaire ; une erreur d'inventaire se propage à tous les éléments.

**Pour MaintiDoc.** Filtre de groupes passé à Qdrant dans chaque requête, refus par défaut, contrôle à l'ouverture des pages et des images, et trois familles de tests automatiques (tests/test_acces.py). Les groupes sont copiés de inventaire.csv dans la charge utile de chaque élément.

### Fiche 5 – Évaluation

**Problème.** Sans jeu de test, on ne sait pas si un changement améliore ou dégrade la recherche.

**Approches courantes.** Un état des lieux des méthodes d'évaluation des systèmes RAG sépare l'évaluation de la recherche de celle de la génération et recense métriques et jeux de données, avec leurs limites [S7].

**Avantages et limites.** Un petit jeu écrit à la main est vérifiable, mais ses résultats sont bruités : sur 20 questions, une question change la mesure de 5 points.

**Pour MaintiDoc.** Jeu de 20 questions avec éléments attendus (document, page), Recall@5 et MRR@10 pour deux configurations (scripts/evaluer_recherche.py). L'évaluation de la génération est prévue en semaine 5.

## 3. Tableau de synthèse

| Bonne pratique | Sources | Décision | Justification pour MaintiDoc |
|---|---|---|---|
| Découper selon la structure, sans traverser une page | [S10], [S11] | Appliquée | Manuels en sections numérotées ; citation exacte par page (src/ingestion/decoupage.py) |
| Ajouter un contexte au passage avant l'encodage | [S11] | Appliquée | En-tête titre + équipement + section, écrit par règle (src/ingestion/decoupage.py) |
| Fusionner par rangs (RRF, k = 60) | [S2], [S9] | Appliquée | Scores BGE-M3 et CLIP non comparables (src/recherche/fusion.py) |
| Recherche hybride mots-clés + embeddings | [S2], [S3], [S11] | Reportée (semaine 5) | À mesurer sur les codes A12 et B15 avant d'ajouter une brique |
| Encodeur texte-image CLIP multilingue | [S5], [S6] | Appliquée | Question française vers image (src/indexation/encodeurs.py) ; deux modèles comparés |
| Indexer directement les pages en images (ColPali) | [S4] | Écartée pour L2 | Coût non mesurable sur notre matériel ; à réévaluer plus tard |
| Filtrer par groupe dans la requête vectorielle | [S1], [S8] | Appliquée | Aucun document interdit n'est candidat (src/indexation/magasin_qdrant.py) |
| Jeu de test et métriques de recherche | [S7] | Appliquée | 20 questions, Recall@5, MRR@10 (scripts/evaluer_recherche.py) |

## 4. Sources

- [S1] Qdrant, « Filtering in Vector Search: When to Use What », documentation. https://qdrant.tech/documentation/search-patterns/vector-search-filtering/
- [S2] Qdrant, « Hybrid and Multi-Stage Queries », documentation. https://qdrant.tech/documentation/search/hybrid-queries/
- [S3] J. Chen, S. Xiao, P. Zhang, K. Luo, D. Lian, Z. Liu, « M3-Embedding: Multi-Linguality, Multi-Functionality, Multi-Granularity Text Embeddings Through Self-Knowledge Distillation », arXiv, 2024. https://arxiv.org/abs/2402.03216
- [S4] M. Faysse et al., « ColPali: Efficient Document Retrieval with Vision Language Models », arXiv, 2024. https://arxiv.org/abs/2407.01449
- [S5] Sentence Transformers, « Image Search », documentation. https://sbert.net/examples/applications/image-search
- [S6] Sentence Transformers, fiche du modèle clip-ViT-B-32-multilingual-v1, Hugging Face. https://huggingface.co/sentence-transformers/clip-ViT-B-32-multilingual-v1
- [S7] H. Yu et al., « Evaluation of Retrieval-Augmented Generation: A Survey », arXiv, 2024. https://arxiv.org/abs/2405.07437
- [S8] OWASP GenAI Security Project, « LLM08:2025 Vector and Embedding Weaknesses », 2025. https://genai.owasp.org/llmrisk/llm082025-vector-and-embedding-weaknesses/
- [S9] G. V. Cormack, C. L. A. Clarke, S. Büttcher, « Reciprocal Rank Fusion outperforms Condorcet and individual Rank Learning Methods », SIGIR 2009 (texte fondateur de la RRF, cité malgré sa date). https://cormack.uwaterloo.ca/cormacksigir09-rrf.pdf
- [S10] Artifex, « Page – PyMuPDF documentation ». https://pymupdf.readthedocs.io/en/latest/page.html
- [S11] Anthropic, « Introducing Contextual Retrieval », 19 septembre 2024. https://anthropic.com/news/contextual-retrieval
