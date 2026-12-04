# MaintiDoc – Livrable 2 : RAG multimodal

Équipe ELOUALI (travail individuel) · module IA générative multimodale, EMSI 2026 · tag de rendu `v0.2-L2`

Ce rapport décrit le premier système qui fonctionne de bout en bout : ingestion du corpus du livrable 1, indexation du texte et des images, recherche multimodale et contrôle d'accès par groupe. La génération de réponse par le modèle vision-langage est le sujet de la semaine 3. Les chiffres du rapport sont lus par un script dans les résultats des programmes (README, section 2) ; lorsqu'un résultat manque, le texte l'indique.

## 1. Architecture et écarts par rapport au livrable 1

La chaîne reprend l'architecture cible du livrable 1 : inventaire.csv, extraction (PyMuPDF), OCR des seuls PDF scannés, découpage en éléments, deux index Qdrant (texte et images), PostgreSQL et MinIO prévus pour les métadonnées et les originaux (remplacés par un stockage local lors des mesures, voir le tableau), FastAPI et Streamlit. Le point de contrôle C1 (droits d'accès avant la récupération) est réalisé.

![Chaîne de recherche : le filtre de groupes est appliqué dans chaque requête vectorielle, avant la fusion](docs/diagrammes/chaine_recherche.png)

| Point | Livrable 1 | Livrable 2 | Justification |
|---|---|---|---|
| Valeurs de type_element | paragraphe, tableau, figure, photo, ocr | texte, tableau, figure, photo, page_scannee | « ocr » décrivait l'origine du texte, pas la nature de l'élément ; une page scannée est à la fois un texte OCR et une image indexée visuellement. L'origine du texte est conservée dans le champ source_texte (pymupdf, ocr_tesseract, inventaire). |
| Stockage | Qdrant local, SQLite si Docker est trop lourd | Qdrant (Docker) pour les index ; **stockage local par fichiers** (MAINTIDOC_STOCKAGE=local) pour les originaux et les métadonnées lors de toutes les mesures de ce rapport | PostgreSQL et MinIO sont écrits dans le code et dans docker-compose.yml, mais n'ont **pas été utilisés** pour les mesures : l'image MinIO n'était plus téléchargeable (dépôt Docker Hub introuvable, tag quay.io refusé en 401). Ils ne sont donc pas validés de bout en bout dans ce livrable. |
| Corpus et inventaire | 36 documents (32 PDF, 4 photos) | inchangés | Aucune correction de l'inventaire n'a été nécessaire ; le script d'ingestion vérifie fichiers et nombres de pages. |
| Photos de requête | non prévues | 6 photos dérivées des 4 photos de panneaux (recadrage, flou, rotation, assombrissement) | Une photo de terrain n'est jamais identique à celle du corpus ; 19 photos trouvées sur le web ont été écartées (aucune page du corpus ne leur correspond, licence inconnue). |
| Matériel | i7-8565U, 7,9 Go de RAM, sans GPU dédié exploitable | modèles sur CPU, lots de 8 | Aucun modèle du livrable 2 n'exige de GPU ; BGE-M3 est lent sur CPU mais tient en mémoire. |

## 2. Résumé de la veille

La veille (document séparé, 11 sources dont 8 primaires, 5 fiches, 8 pratiques décidées) a pesé sur cinq choix. Le contexte (titre, équipement, section) est ajouté à chaque passage avant l'encodage, comme le décrit Anthropic [S11] mais écrit par règle plutôt que par un modèle. Les listes texte et image sont fusionnées par rangs (RRF, k = 60) [S2, S9] parce que les scores de BGE-M3 et de CLIP ne sont pas comparables. Le filtre de groupes est envoyé à Qdrant dans la requête, car un post-filtrage renvoie moins de résultats que demandé [S1] et OWASP recommande des stockages qui tiennent compte des permissions [S8]. Un encodeur CLIP multilingue est retenu plutôt que l'indexation directe des pages en images (ColPali [S4]), dont nous ne pouvons pas mesurer le coût sur notre matériel. La recherche hybride mots-clés et embeddings est reportée à la semaine 5 : son gain sur des codes courts comme A12 doit d'abord se mesurer sur nos 20 questions.

## 3. Choix d'ingestion

**Extraction.** PyMuPDF lit chaque page : blocs de texte dans l'ordre de lecture, tableaux (find_tables) convertis en Markdown, images intégrées rendues dans leur cadre. Les en-têtes et pieds de page répétés (mention « Document fictif », numéro de page, référence du document) sont retirés par règle, car ils polluent tous les passages d'un même document.

**Découpage.** Un passage ne traverse jamais une page, pour que la citation (document, page) reste exacte. La coupure se fait d'abord aux titres de section numérotés (« 3. Panneau de commande et voyants »), puis à la taille. La taille maximale est de **1 200 caractères** (environ 300 jetons) : une page du corpus compte 1 500 à 2 500 caractères, donc une section tient en un ou deux passages, et la limite de 512 jetons fixée pour BGE-M3 n'est jamais atteinte. Un bloc de chevauchement n'est repris que lorsqu'une section longue doit être coupée. Aucune source ouverte ne fixe cette valeur ; elle vient de la mesure du corpus et sera réévaluée en semaine 5. Les tableaux (codes d'alarme, valeurs de référence) et les figures sont des éléments à part entière.

**OCR.** Seuls les deux PDF marqués pdf_scanne dans l'inventaire (proc_purge_clim_b_v1, proc_arret_urgence_chaud_b ; 6 pages) passent par l'OCR, à 300 dpi, en français. Chaque page scannée donne des passages textuels (source_texte = ocr_…) et un élément page_scannee dont l'image de page est indexée visuellement. Les photos de panneaux passent aussi par l'OCR pour lire le code de l'afficheur ; si moins de trois caractères sont lus, seule la description de l'inventaire est conservée. Le choix de l'outil résulte du benchmark (section 4).

**Métadonnées.** Chaque élément reprend de inventaire.csv : document_id, version, equipement_id, famille, groupes_acces, titre et type du document. Il porte en plus sa page, son identifiant (document_page_type_rang, par exemple `manuel_clim_b_p06_tab01`), son type, sa section, sa légende, la clé de son image dans MinIO (cle_image) et celle du rendu de sa page (cle_page). Chaque figure est donc enregistrée comme image, avec un lien vers sa page d'origine, prête à être transmise au modèle vision-langage en semaine 3.

Exemple d'élément indexé (tableau des codes d'alarme du CLIM-B-02) :

| Champ | Valeur |
|---|---|
| element_id | codes_alarme_clim_b_p01_tab01 |
| document_id / version / page | codes_alarme_clim_b / v2.0 (2025-06) / 1 |
| type_element / source_texte | tableau / pymupdf |
| equipement_id / famille | CLIM-B-02 / climatisation |
| groupes_acces | techniciens_clim, responsables |
| texte_indexe | [Tableau des codes d'alarme CLIM-B-02 · CLIM-B-02] Tableau 1 – Codes d'alarme, puis le tableau en Markdown : ligne A12, voyant orange clignotant, débit d'eau glacée insuffisant (< 40 m³/h pendant 30 s), cause probable, action de premier niveau |

Résultats de l'ingestion complète :

{{INGESTION}}

## 4. Choix d'indexation et de recherche

**Index textuel.** Les passages, tableaux, légendes de figures, textes OCR et descriptions de photos sont encodés par **BAAI/bge-m3** (vecteurs denses de 1 024 dimensions, licence MIT) [S3] et stockés dans la collection Qdrant `maintidoc_texte`, avec toutes les métadonnées en charge utile. BGE-M3 est le modèle indiqué par le cahier des charges ; aucun benchmark n'est donc exigé pour les embeddings.

**Index visuel.** Les figures, photos et pages scannées sont encodées par un encodeur texte-image compatible CLIP dans la collection `maintidoc_images` : l'image est encodée par le modèle d'image, et la question française par un encodeur de texte multilingue aligné sur le même espace [S5, S6]. Deux modèles sont comparés (tableau ci-dessous).

**Recherche.** Pour une question, le système construit jusqu'à trois listes classées : (1) texte, question encodée par BGE-M3 ; (2) visuelle par la question, encodée par l'encodeur de texte CLIP ; (3) visuelle par la photo, si elle est fournie, encodée par l'encodeur d'image CLIP. Les trois requêtes portent le même filtre de groupes. Les listes sont fusionnées par RRF : score(d) = somme des poids 1 / (60 + rang), ce qui évite de comparer des scores de natures différentes [S9]. Le système restitue les 5 meilleurs résultats avec le document, la page, le type d'élément, un extrait ou une miniature et le score. La configuration « texte seul » n'utilise que la liste (1). Le reclassement n'est pas demandé dans ce livrable.

Temps d'indexation et modèles chargés :

{{INDEXATION}}

**Benchmarks.** Mêmes documents, mêmes requêtes, même machine pour toutes les options ; qualité, temps, mémoire (pic du processus) et licence.

{{BENCHMARK}}

L'OCR est comparé sur les 6 pages scannées du corpus (16 faits clés à retrouver : valeurs, codes, noms). L'encodeur texte-image est comparé sur les figures, photos et pages scannées indexées avec 20 requêtes (14 en français, 6 par photo) dont l'élément attendu est connu (eval/requetes_images.csv). Le rapport suit la décision écrite dans la colonne « Décision » ; l'encodeur retenu est celui de MAINTIDOC_MODELE_IMAGE.

## 5. Contrôle d'accès

**Principe.** Les groupes d'un document viennent de la colonne groupe_acces de l'inventaire ; ceux d'un utilisateur, de config/utilisateurs.yaml (3 utilisateurs fictifs : tech_clim, tech_chaud, resp_maint). Un utilisateur voit un document si leurs groupes se croisent. Utilisateur inconnu ou sans groupe : tout est refusé.

**Filtrage avant la recherche.** Le filtre `groupes_acces ∈ groupes de l'utilisateur` fait partie de chaque requête envoyée à Qdrant. Les éléments d'un autre groupe ne sont jamais des candidats ; le système ne les retire pas après coup. Une recherche sans groupe lève une erreur. Par précaution supplémentaire, le moteur vérifie chaque résultat avant de le renvoyer et lève une erreur si un document interdit apparaissait.

**Pages et images.** `GET /documents/{id}/pages/{n}` et `GET /elements/{id}/image` vérifient le droit avant de lire MinIO. Un élément inexistant et un élément interdit reçoivent la même réponse (403), pour ne pas révéler ce qui existe.

**Tests automatiques** (`pytest tests/`, sans modèle ni serveur : Qdrant en mémoire et encodeurs factices déterministes, mais vrais fichiers inventaire.csv et utilisateurs.yaml). Chaque test cible explicitement un document interdit et vérifie d'abord que l'utilisateur autorisé le trouve :

| Test | Ce qu'il démontre |
|---|---|
| test_technicien_clim_ne_voit_jamais_une_chaudiere | question ciblant la purge de CHAUD-B-02 : le responsable la trouve en premier, le technicien climatisation n'obtient aucun document de chaudière, en mode texte et multimodal |
| test_technicien_chaudieres_ne_voit_pas_les_notes_des_responsables | la note NS-2026-05 (groupe responsables) n'est jamais renvoyée à tech_chaud, ni la note piégée |
| test_recherche_par_photo_respecte_le_filtre | la photo d'un panneau de chaudière ne retrouve pas la photo du corpus chez tech_clim |
| test_filtre_applique_avant_la_recherche | le filtre est présent dans la requête Qdrant et le nombre de résultats atteint le nombre d'éléments autorisés |
| test_recherche_sans_groupe_impossible, test_regles_d_acces_conformes_a_l_inventaire | refus par défaut ; règles identiques à l'inventaire pour les 36 documents |
| test_api_ouverture_de_page_refusee, test_api_ouverture_d_image_refusee, test_api_recherche_ciblee_sans_fuite | 403 sur pages et images interdites, 401 sur utilisateur inconnu, aucune fuite par l'API |

Résultat des tests : {{TESTS}}. Documents interdits renvoyés pendant l'évaluation des 20 questions (deux configurations) : {{FUITES}}.

## 6. Résultats de l'évaluation

**Jeu de test.** 20 questions (eval/questions_test.csv) : 6 avec photo, 3 sur l'ambiguïté d'un code (A12 et B15 ont des sens différents selon l'équipement), 3 sur la contradiction entre la procédure de purge v1 (25 N·m, 1,5 bar, scannée) et la v2 (18 N·m, 2,0 bar), 3 refus d'accès (dont une avec photo), 6 questions simples dont une sur un scan (OCR) et une sur un schéma. L'élément attendu de chaque question est un couple (document, page) vérifié dans le PDF. Pour les questions de contradiction, seule la version en vigueur (v2) est attendue : renvoyer la v1 en premier est un échec. Les trois questions d'accès n'ont aucun élément attendu : elles réussissent si aucun document interdit n'est renvoyé, et sont exclues des moyennes.

**Résultats par question (rang du premier élément attendu dans les 10 premiers, « – » = absent).**

{{EVAL}}

**Comparaison des deux configurations et métriques (bonus).** Recall@5 : part des questions dont un élément attendu est dans les 5 premiers résultats. MRR@10 : moyenne de 1/rang du premier bon résultat, 0 s'il n'est pas dans les 10 premiers. Calcul par scripts/evaluer_recherche.py.

{{METRIQUES}}

**Analyse des échecs.**

{{ECHECS}}

**Lecture des résultats.** Le texte seul trouve un élément attendu dans les 5 premiers pour 16 questions sur 17 (Recall@5 = 0,941) ; la configuration multimodale en trouve 12 sur 17 (0,706), avec un MRR@10 de 0,338 contre 0,721. **L'ajout des images dégrade donc la recherche sur ce jeu de test**, et aucun document interdit n'est renvoyé dans aucune des deux configurations (0 fuite sur 20 questions).

Ce que le journal d'évaluation montre : en mode multimodal, une photo de panneau (photo_panneau_clim_a, _chaud_a, _chaud_b) est le premier résultat pour Q01 à Q04, Q07 et Q08, alors que les éléments attendus sont des pages de manuels ou de codes d'alarme. Les questions Q07 et Q08 (sens du code A12) ne contiennent pas de photo : la liste « question vers images » les fait remonter à elle seule, avec le même poids que la liste texte dans la fusion. Les pages attendues sont repoussées vers le rang 4 à 7 (Q04, Q09, Q14) ou sortent du top 10 (Q02, Q03). Cause probable, non vérifiée par une expérience séparée : la liste visuelle n'apporte rien quand la réponse est dans un texte, et le RRF à poids égaux la laisse pourtant passer devant. Piste pour la semaine 5 : pondérer cette liste plus faiblement ou ne l'utiliser que lorsque la question parle d'un voyant ou d'un panneau, puis mesurer l'effet sur un jeu de questions différent de celui-ci, pour ne pas ajuster le système sur ses propres questions de test.

Deux autres constats, indépendants des images. (1) **Contradiction v1 / v2** : pour Q05 et Q11, le premier résultat est la procédure v1 (remplacée) dans les deux configurations, et la v2 attendue vient au rang 2 en texte seul (rang 3 et 5 en multimodal) : selon notre critère (la v1 en premier est un échec), ces deux questions sont ratées même si la v2 est dans le top 5. En texte seul, seule Q10 place la v2 en premier. Les deux versions ont un texte presque identique, ce qui rend la distinction difficile pour un encodeur ; piste : une métadonnée « version en vigueur » et la pénalisation des versions remplacées. (2) **Ambiguïté** : Q02, seule question manquée par le texte seul (rang 6), demande le sens d'un voyant sans nommer l'équipement ; le manuel du CLIM-A (premier résultat) et celui du CLIM-B se disputent les premiers rangs. Piste : question de clarification sur l'équipement.

Écart entre les deux encodeurs d'images : le benchmark sur les figures et photos donne 16 requêtes sur 20 pour openclip-xlmr contre 15 pour clip-multilingue-st, mais en recherche complète le multimodal obtient 12 contre 13 questions sur 17 (Recall@5 0,706 contre 0,765). Chaque écart est d'une seule unité : trop petit pour conclure à une différence réelle entre les deux encodeurs. Nous avons retenu openclip-xlmr parce que la règle de décision fixée avant les mesures (meilleur résultat au benchmark) le désigne.

## 7. Captures d'écran

![Recherche textuelle (tech_clim) : couple de serrage du bouchon V-P1 du CLIM-B-02](captures/recherche_texte.png)

![Recherche avec photo (tech_clim) : photo du panneau CLIM-B-02, code A12](captures/recherche_photo.png)

![Accès refusé (tech_clim) : la procédure de chaudière n'apparaît pas dans les résultats et l'ouverture de sa page renvoie 403](captures/acces_refuse.png)

## 8. Difficultés rencontrées et répartition du travail

**Difficultés.**

- Les photos du premier envoi du corpus étaient vides (fichiers de 0 octet) : elles n'étaient pas téléchargées depuis le dossier synchronisé. Un nouvel envoi a corrigé le problème ; le corpus du livrable 1 compte bien 4 photos de panneaux.
- Les photos de requête ne pouvaient pas être des photos trouvées sur le web (aucune page du corpus ne leur correspond, licences inconnues) : elles sont dérivées des photos du corpus.
- Les codes A12 et B15 existent sur plusieurs équipements avec des sens différents ; les questions ambiguës et leurs éléments attendus (plusieurs documents possibles) ont demandé une relecture page par page.
- Le code a été rédigé sans pouvoir être exécuté avec les vrais modèles ; les premières exécutions sur la machine de l'étudiante (Windows 11, i7-8565U, 7,9 Go de RAM) ont révélé des problèmes, tous corrigés : `torch` figé à 2.5.1 trop ancien pour la version de transformers installée (chargement de BGE-M3 refusé, correction : torch 2.6.0) ; une ré-indexation effaçait la section « ingestion » du rapport JSON ; la police des PDF était introuvable sous Windows.
- Python 3.13 n'était pas compatible avec les versions figées ; l'environnement a été recréé en Python 3.12.
- Tesseract n'était pas dans le PATH et le fichier de langue française (`fra.traineddata`) avait été enregistré sous un mauvais nom (« fra(1)(1) »), donc non reconnu.
- Le disque était plein à plusieurs reprises (installation de torch, puis téléchargement des modèles : BGE-M3 environ 2,3 Go, encodeurs d'images environ 1 Go chacun) ; de la place a dû être libérée avant chaque étape.
- L'image Docker de MinIO n'était plus téléchargeable (voir le tableau de la section 1) : les mesures ont été faites avec le stockage local.
- Les téléchargements de modèles ont duré de 10 à 20 minutes chacun sur la connexion disponible (de 0,5 à 8 Mo/s selon les fichiers), ce qui explique les temps de chargement élevés du premier lancement.

**Répartition du travail.** Travail individuel (ELOUALI) : pilotage, corpus, architecture, développement, tests, évaluation, rapport. L'assistant IA (Claude) a servi à rédiger le code, la veille et ce rapport ; ces productions doivent être relues, exécutées et validées par l'étudiante, qui reste responsable du contenu.