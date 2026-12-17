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

*Bilan établi le 2026-12-17, d'après le code et les sorties des notebooks (branche `ahmed/alpha-figures`).*

### Résultats sur Validation (565 utilisateurs ayant au moins une note ≥ 4 en Validation, K = 10)

Source : `notebooks/05_hybrid_alpha_ahmed.ipynb`. Candidats : tous les films non vus dans Train. Pertinent : note ≥ 4 en Validation.

| Modèle | P@10 | R@10 | NDCG@10 |
|---|---:|---:|---:|
| Aléatoire | 0,0009 | 0,0008 | 0,0007 |
| Content-Based seul (genres, α = 0) | 0,0030 | 0,0093 | 0,0058 |
| Popularité seule (moyenne pondérée, m = 50, α = 1) | 0,0343 | 0,0551 | 0,0541 |
| **Hybride popularité + content (α = 0,8)** | **0,0366** | **0,0551** | **0,0582** |

Le « collaboratif » de l'hybride est pour l'instant la **popularité**, pas un vrai modèle collaboratif. Le gain de l'hybride (+7,5 % en NDCG) est modeste.

Autres résultats :
- **Volet B (non supervisé)** : K-Means k = 2 (silhouette 0,125), CAH Ward (0,102), DBSCAN 2 clusters + 6,6 % de bruit (0,304 hors bruit). L'ACP en 2D explique 40,4 % de la variance. Segments peu séparés.
- **Volet A (supervisé)** : notebook écrit, **jamais exécuté** : aucun résultat.
- **Cold start** : 7,4 % des notes de Validation et 9,5 % de Test portent sur des films absents de Train.

### Statut par partie

| Partie | Fichiers | Statut |
|---|---|---|
| EDA | `01_data_analysis.ipynb` (Asma), `01_data_analysis_ahmed.ipynb` | Terminée |
| Nettoyage, exports `*_clean.csv` | `02_data_preprocessing.ipynb` | Terminé (les cellules CF 42-49 sont une démo sur toutes les notes, pas une évaluation) |
| Split temporel 80/10/10 | `src/split.py`, `00_reference_split_ahmed.ipynb` | Terminé : 80 896 / 10 122 / 9 818, aucun chevauchement |
| Features supervisées, `user_genre_matrix.csv` | `03_feature_engineering.ipynb` | Terminé (Train uniquement, leave-one-out) |
| Métriques communes + tests | `src/evaluation.py`, `tests/test_evaluation.py` | Terminé, 14 tests OK |
| Content-Based | `src/content_based.py` (`get_scores`), `03_content_based.ipynb` | Fait, **à améliorer** : genres seuls, tags non utilisés, genres non fusionnés en un token (`sci`/`fi`, `no`/`genres`/`listed`) |
| Hybride, réglage de α | `src/hybrid.py`, `05_hybrid_alpha_ahmed.ipynb` | **En cours** : α réglé avec la popularité ; la cellule de contrôle aléatoire écrase `results` (affiche α = 1,0 et une couverture de 0,7 % qui sont ceux de la popularité) |
| Cold start | `07_cold_start_ahmed.ipynb` | Analyse faite (top populaires par genre), pas encore branchée |
| Non supervisé | `src/unsupervised.py`, `05_unsupervised.ipynb` | Fait, **à relancer** : sorties obtenues avec la matrice dérivée de toutes les notes (Validation/Test inclus), alors que la matrice Train-only d'Asma existe maintenant |
| Supervisé | `06_supervised.ipynb` | Écrit, **à exécuter** |
| **Collaborative Filtering (biais, SVD)** | `src/collaborative.py` prévu | **Manquant** |
| Mood-Based, diversité, explications | — | Manquant |
| API | `backend/main.py` | Endpoints prêts, **scores factices** |
| Interface | `frontend/` (React landing page, démo Streamlit `app.py`) | Maquette, **scores factices** |
| Rapport | `docs/rapport/` | Plan + section 3 rédigés |
| Évaluation finale sur Test | — | Non faite (normal) |

### Prochaine étape recommandée

Construire `src/collaborative.py` (Aziz) : matrice creuse utilisateurs-films sur Train, baseline par biais, puis SVD (`scipy.sparse.linalg.svds` ou `TruncatedSVD`), exposant `get_scores(user_id, movie_ids)` normalisé entre 0 et 1. Mesurer RMSE/MAE et P@10/R@10/NDCG@10 sur Validation, puis remplacer la popularité par le SVD dans `05_hybrid_alpha_ahmed.ipynb` et régler α à nouveau.

## Prochaines étapes

1. **Collaborative Filtering** (Aziz) : `src/collaborative.py`, matrice creuse sur Train, baseline par biais (moyenne globale + biais utilisateur + biais film), SVD ; RMSE/MAE et P@10/R@10/NDCG@10 sur Validation, comparaison avec la popularité et le Content-Based.
2. **Corrections en cours** : Content-Based (tokens de genres, tags filtrés par date), notebook hybride (`results` écrasé), relance de `05_unsupervised.ipynb` sur la matrice Train-only, exécution de `06_supervised.ipynb`.
3. **Hybride** (Ahmed) : remplacer la popularité par le SVD, régler `alpha` sur Validation, mesurer la couverture du catalogue.
4. **Cold start** : popularité par genre pour les nouveaux utilisateurs et les films absents de Train.
5. **Mood-Based, diversité et explications.**
6. **Brancher les vrais modèles** dans l'API FastAPI puis dans l'interface React (sans changer le format des réponses).
7. **Évaluation finale sur Test** (une seule fois), puis rapport.
