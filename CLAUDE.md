# CineMatch AI — Instructions pour Claude Code

## Projet

CineMatch AI est un système de recommandation de films et de séries (type Netflix), construit sur **MovieLens Latest Small** (`movies.csv`, `ratings.csv`, `tags.csv`, `links.csv`).

Trois approches, combinées à la fin :

1. **Content-Based** : TF-IDF sur les genres et les tags, puis similarité cosinus.
2. **Collaborative Filtering** : matrice utilisateurs-films creuse, baseline par biais, puis SVD.
3. **Hybride** : `score = alpha * score_collaboratif + (1 - alpha) * score_content`. `alpha` est réglé **sur Validation**, jamais choisi arbitrairement.

Fonctionnalités prévues ensuite : recommandations selon l'humeur (Mood-Based), diversité, explications des recommandations, API FastAPI et interface React.

C'est un projet d'apprentissage (niveau intermédiaire Python / ML), organisé en séances guidées. Le travail se fait surtout dans des notebooks Jupyter.

## Équipe

- **Ahmed Aissa** : chef de projet, moteur hybride, réglage de `alpha`, intégration API.
- **Asma Limayem** : données, EDA, nettoyage, split, variables des volets A et B.
- **Eya Hmad** : Content-Based, volet B (clustering), Mood-Based et explications.
- **Aziz Jomma** : Collaborative Filtering (biais, SVD), évaluation, volet A (supervisé), frontend React.

## Stack

Python, Pandas, NumPy, scikit-learn, SciPy (matrices creuses), Matplotlib/Seaborn, Jupyter, FastAPI, React.js, Git/GitHub.

## Structure du dépôt

```text
CineMatch-AI/
├── CLAUDE.md              ← ce fichier
├── README.md              ← installation, API, consignes frontend, workflow Git
├── docs/
│   ├── conventions.md     ← règles communes de l'équipe (split, métriques, interface des modèles)
│   ├── ia_declaration.md
│   ├── figures/           ← figures du rapport (PNG)
│   └── rapport/           ← plan.md, 03_data_preparation.md
├── data/
│   ├── raw/               ← fichiers MovieLens d'origine (ne jamais modifier)
│   └── processed/         ← *_clean.csv, ratings_cf.csv, train/validation/test.csv,
│                            features_supervised.csv, user_genre_matrix.csv
├── notebooks/
│   ├── 00_reference_split_ahmed.ipynb
│   ├── 01_data_analysis.ipynb, 01_data_analysis_ahmed.ipynb
│   ├── 02_data_preprocessing.ipynb
│   ├── 03_content_based.ipynb, 03_feature_engineering.ipynb
│   ├── 05_hybrid_alpha_ahmed.ipynb, 05_unsupervised.ipynb
│   ├── 06_supervised.ipynb
│   └── 07_cold_start_ahmed.ipynb
├── src/                   ← split.py, evaluation.py, content_based.py, hybrid.py, unsupervised.py
│                            (collaborative.py à créer)
├── tests/                 ← test_evaluation.py (python -m pytest tests -q)
├── backend/               ← API FastAPI (main.py, scores factices pour l'instant)
├── frontend/              ← React (Vite) + démo Streamlit (app.py)
└── requirements.txt
```

`data/` n'est pas versionné (voir `.gitignore`). Un éventuel dossier `models/` (artefacts sauvegardés) ne doit pas l'être non plus.

## Règles à respecter absolument

### Split et Data Leakage

- Split **temporel proportionnel par utilisateur**, toujours via `from src.split import temporal_split` : notes triées par `userId`, `timestamp`, `movieId` ; les 80 % les plus anciennes en **Train**, les 10 % suivantes en **Validation**, les 10 % les plus récentes en **Test**. Les utilisateurs avec moins de 3 notes restent dans Train (aucun sur Latest Small). Dimensions de référence : 80 896 / 10 122 / 9 818.
- Toute statistique basée sur les notes (moyennes, biais, popularité, profils utilisateurs) se calcule **uniquement sur Train**.
- Les hyperparamètres et `alpha` se règlent **sur Validation**.
- **Test n'est jamais chargé** pendant le développement : il sert une seule fois, pour l'évaluation finale.
- Les tags ont un horodatage : `tags_text` construit avec tous les tags peut contenir des informations futures. Le signaler, et comparer avec une version « genres seuls » ou filtrer les tags par date.

### Données

- Toujours garder une copie brute (`*_raw`) avant de nettoyer.
- Ne pas supprimer automatiquement les NaN ni les doublons `(userId, movieId)` : inspecter, puis documenter la règle choisie.
- Les notes dont le film est absent du catalogue (`left_only`) restent utiles au Collaborative Filtering.
- Ne pas déclarer les données « propres » sans avoir regardé les sorties réelles des contrôles.

### Code

- Matrices creuses (`scipy.sparse`) pour TF-IDF et la matrice utilisateurs-films. Ne pas construire de matrice dense de similarité complète (≈ 750 Mo sur Latest Small) : calculer à la demande.
- Les genres sont transformés en un seul token avant TF-IDF (`Sci-Fi` → `scifi`, `Film-Noir` → `filmnoir`).
- Toujours comparer un modèle à une **baseline** (popularité calculée sur Train).
- Métriques de classement : Precision@10, Recall@10 et NDCG@10 (`src/evaluation.py`), un film étant pertinent si sa note en Validation est ≥ 4 ; candidats = films non vus dans Train. Métriques de prédiction de note : RMSE et MAE.
- Chaque modèle de recommandation expose `get_scores(user_id, movie_ids) -> {movieId: score}` avec des scores entre 0 et 1 (voir `docs/conventions.md`).

### Façon de travailler

- Expliquer en **français**, de manière pédagogique : le but est que l'étudiant comprenne, pas seulement que le code tourne.
- Avancer étape par étape, en respectant `docs/conventions.md` et la section Avancement ci-dessous.
- Proposer le code cellule par cellule pour les notebooks, puis vérifier les sorties avec l'étudiant.
- Demander avant de supprimer des fichiers ou de réécrire un notebook existant.

## Avancement

*Bilan du 2026-12-20, branche `ahmed/finalisation` (fusion de `ahmed/backend-real-models`, `ahmed/hybrid-rerun`, `ahmed/frontend-team-photo` et `eya/content-fix`).*

### Résultats sur Validation (565 utilisateurs ayant au moins une note ≥ 4 en Validation, K = 10)

Candidats : tous les films non vus dans Train. Pertinent : note ≥ 4 en Validation. Couverture : part du catalogue présente dans au moins un top 10.

| Modèle | P@10 | R@10 | NDCG@10 | Couverture |
|---|---:|---:|---:|---:|
| Aléatoire | 0,0009 | 0,0008 | 0,0007 | 44,2 % |
| Content-Based (genres seuls) | 0,0030 | 0,0083 | 0,0053 | 7,4 % |
| Popularité (moyenne pondérée, m = 50) | 0,0343 | 0,0551 | 0,0541 | 0,7 % |
| Popularité + content (α = 0,8) | 0,0370 | 0,0558 | 0,0584 | 0,8 % |
| SVD + content (α = 0,8) | 0,0478 | 0,0842 | 0,0786 | 4,4 % |
| **SVD seul (PureSVD, k = 12, α = 1)** | **0,0485** | **0,0896** | **0,0807** | 4,1 % |

Sources : `05_hybrid_alpha_ahmed.ipynb`, `04_collaborative_svd.ipynb`, `03_content_based.ipynb`.
- Meilleur α (règle : NDCG@10 de Validation) = **1** : le content n'ajoute rien au NDCG du SVD (il bat toutefois le contrôle aléatoire, 0,0722 à α = 0,8). Choix final 1 ou 0,8 à décider en équipe avant le Test.
- Prédiction de note (RMSE Validation) : moyenne 1,062 ; biais 0,894 ; biais + SVD des résidus (k = 20) **0,888**.
- Content-Based : les tags font baisser le NDCG (0,0033 contre 0,0052 pour les genres seuls, quel que soit leur poids) : `get_scores` = genres seuls.
- **Volet A** (`06_supervised.ipynb`) : régression logistique retenue (F1 0,671, AUC 0,768), régression linéaire retenue (RMSE 0,898, R² 0,28). Écart Train/Validation faible : pas de fuite. Test verrouillé (`RUN_TEST = False`).
- **Volet B** (`05_unsupervised.ipynb`, matrice Train d'Asma) : K-Means k = 2 (silhouette 0,118), CAH (0,099), DBSCAN 1 seul groupe + 5,6 % de bruit. ACP 2D : 39,2 %. Segments peu séparés, descriptifs.
- **Cold start** : 7,4 % des notes de Validation et 9,5 % de Test portent sur des films absents de Train.

### Statut par partie

| Partie | Statut |
|---|---|
| EDA, nettoyage, split, features, métriques (33 tests) | Terminé |
| Content-Based, collaboratif (biais, SVD, PureSVD), hybride | Terminé sur Validation |
| Volets A et B | Terminés sur Validation ; volet B : repli Train-only corrigé par Eya (`tests/test_unsupervised.py`) |
| Cold start, Mood-Based, diversité (MMR), explications | Terminé : `src/cold_start.py`, `mood.py`, `diversity.py`, `explain.py`, `08_cold_start_diversity_ahmed.ipynb` |
| Sauvegarde des modèles | `src/model_store.py` (`models/`, non versionné) |
| API `backend/main.py` | Vrais modèles branchés, `/metrics` rempli (`docs/results/validation_metrics.json`) |
| Frontend React | Page + application reliée à l'API (`LiveApp.jsx`, `MetricsTable.jsx`), photos des 4 membres |
| Démo vidéo | Enregistrée (parcours complet page → application → API) |
| Rapport | Sections 2 et 3, rapport d'avancement PDF, `travail_ahmed_aissa.pdf` ; rapport final après le Test |
| Évaluation finale sur Test | Script prêt et vérifié sur Validation (`scripts/final_test_evaluation.py --check-on-validation`) ; **en attente de la décision d'équipe** sur α et les critères (`docs/criteres_succes.md`, section 5) |

## Prochaines étapes

1. **Décision d'équipe** (α = 1 proposé, critères de `docs/criteres_succes.md`) : cocher la section 5 et committer **avant** le Test.
2. **Évaluation finale sur Test** (une seule fois) : `python scripts/final_test_evaluation.py --alpha 1.0 --i-confirm-models-are-frozen`, puis `RUN_TEST = True` dans `06_supervised.ipynb`.
3. **Rapport final** (résultats de Test comparés aux critères) et soutenance.
