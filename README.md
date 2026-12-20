# CineMatch-AI

Système intelligent de recommandation de films et de séries, basé sur le dataset MovieLens. Le projet combine du Machine Learning (supervisé, non supervisé, recommandation), une API FastAPI et une application web React.

> **Rapport final : [`docs/rapport/rapport_final_CineMatch.pdf`](docs/rapport/rapport_final_CineMatch.pdf)**
> (version texte : [`docs/rapport/rapport_final.md`](docs/rapport/rapport_final.md)).
> Lancer la démo : voir [Frontend (React)](#frontend-react).

## Approches

- **Content-Based Filtering** : recommandation selon les genres (TF-IDF + similarité cosinus) ; les tags, testés, faisaient baisser le NDCG.
- **Collaborative Filtering** : recommandation selon les interactions utilisateurs-films (SVD).
- **Hybrid Recommendation** : `score = alpha × collaboratif + (1 − alpha) × content`, avec `alpha` réglé sur le jeu de validation.
- **Volet A (supervisé)** : classification « aime / n'aime pas » (note ≥ 4) et régression de la note.
- **Volet B (non supervisé)** : segmentation des utilisateurs (ACP, K-Means, CAH, DBSCAN).

## Équipe

| Membre | Rôle |
|---|---|
| Ahmed Aissa | Chef de projet, moteur hybride, API FastAPI, rapport |
| Asma Limayem | Data Engineer (EDA, préparation des données, variables des volets A et B) |
| Eya Hmad | Content-Based Filtering, volet B (clustering) |
| Aziz Jomma | Évaluation, volet A (supervisé), SVD, **frontend React** |

## Structure du projet

```text
CineMatch-AI/
├── data/
│   ├── raw/          # données brutes (non versionnées)
│   └── processed/    # données préparées
├── notebooks/        # notebooks d'analyse et d'expérimentation
├── src/              # code Python (split, modèles, évaluation, hybride)
├── tests/            # tests automatiques
├── backend/          # API FastAPI
├── frontend/         # application React (Vite)
├── docs/             # documentation, conventions, plan du rapport
└── requirements.txt
```

## Installation

```bash
python -m venv .venv
.venv\Scripts\Activate.ps1      # Windows PowerShell (la ligne doit commencer par (.venv))
pip install -r requirements.txt
```

## Données

Télécharger **MovieLens Latest Small** : https://files.grouplens.org/datasets/movielens/ml-latest-small.zip
puis placer `movies.csv`, `ratings.csv`, `tags.csv` et `links.csv` dans `data/raw/`.

Vérification : `ratings.csv` doit avoir **100 836 lignes**, **610 utilisateurs** et `movies.csv` **9 742 films**. Si ce n'est pas le cas, ce n'est pas la bonne version (32M, 25M...).

## Règles du projet

Voir `docs/conventions.md`. L'essentiel :

- Split **temporel par utilisateur** : 80 % des notes les plus anciennes en Train, 10 % en Validation, 10 % les plus récentes en Test (`from src.split import temporal_split`).
- Le Test n'est jamais utilisé pour entraîner ni pour choisir un paramètre. Les statistiques basées sur les notes sont calculées uniquement sur Train.
- Chaque modèle expose `get_scores(user_id, movie_ids) -> {movieId: score}` avec des scores entre 0 et 1.

## Résultats

### Évaluation finale sur Test (559 utilisateurs, une seule exécution, le 20/12/2026)

Choix figés avant le Test (`docs/criteres_succes.md`) : α = 1 (SVD seul). Modèles réentraînés sur Train + Validation.

| Modèle | P@10 | R@10 | NDCG@10 | Couverture |
|---|---:|---:|---:|---:|
| Content-Based (genres) | 0,0016 | 0,0029 | 0,0028 | 6,7 % |
| Popularité (baseline) | 0,0299 | 0,0516 | 0,0482 | 0,8 % |
| **SVD (PureSVD, α = 1), modèle retenu** | **0,0462** | **0,0962** | **0,0816** | **4,4 %** |
| Nouvel utilisateur (genres choisis) | 0,0138 | 0,0336 | 0,0240 | 0,4 % |

| Critère de succès | Seuil | Test |
|---|---|---|
| NDCG@10 SVD vs popularité | ≥ +20 % | **+69 %** |
| Couverture | ≥ 3 % | **4,4 %** |
| Nouvel utilisateur vs popularité globale | ≥ 0,8 | **0,88** |
| Volet A : F1 / AUC (régression logistique) | ≥ 0,62 / ≥ 0,72 | **0,662 / 0,753** |
| Volet A : RMSE (régression linéaire) vs moyenne de Train | ≤ −10 % | **−15 %** (0,914 contre 1,076) |

Les cinq critères sont atteints. Fichiers : `docs/results/test_metrics.json`, `docs/results/test_metrics_supervised.json`.
**Le Test ne doit plus être relancé.**

### Validation (565 utilisateurs), qui a servi aux choix

| Modèle | P@10 | R@10 | NDCG@10 | Couverture |
|---|---:|---:|---:|---:|
| Popularité (baseline) | 0,0343 | 0,0551 | 0,0541 | 0,7 % |
| Content-Based (genres) | 0,0030 | 0,0083 | 0,0053 | 7,4 % |
| Hybride SVD + content (α = 0,8) | 0,0478 | 0,0842 | 0,0786 | 4,4 % |
| **SVD seul (PureSVD, α = 1)** | **0,0485** | **0,0896** | **0,0807** | 4,1 % |

- Prédiction de note (RMSE) : moyenne 1,062 ; biais + SVD des résidus 0,888.
- Volet A : régression logistique (F1 0,671, AUC 0,768) ; régression linéaire (RMSE 0,898).
- Volet B : segments peu séparés (silhouette K-Means 0,118).
- Diversité (MMR λ = 0,8) : −1,9 % de NDCG, +10 % de diversité intra-liste.

Sources : `notebooks/03` à `08`, `docs/results/validation_metrics.json`.

## API (backend)

Lancer l'API depuis la **racine** du projet, avec `(.venv)` actif :

```bash
uvicorn backend.main:app --reload
```

- API : http://localhost:8000
- Documentation interactive (tester les endpoints) : http://localhost:8000/docs

L'API sert les **vrais modèles**, entraînés sur Train (ceux qui ont été évalués) : SVD (PureSVD), Content-Based,
hybride, cold start, humeur, diversité et explications (`src/recommender.py`). Au premier lancement, le SVD est
entraîné puis sauvegardé dans `models/` (non versionné) ; les lancements suivants le rechargent (`src/model_store.py`).
Le démarrage prend environ 20 secondes.

### Endpoints

| Méthode | URL | Rôle |
|---|---|---|
| GET | `/recommendations/{user_id}?alpha=1&top_n=10&mood=&diversity=false` | Top N d'un utilisateur connu (`user_id` de 1 à 610). `alpha` de 0 à 1 (défaut 1 = SVD seul). `mood` et `diversity` optionnels |
| GET | `/movies/search?q=matrix&limit=20` | Recherche par titre (les plus populaires d'abord) |
| GET | `/movies/{movie_id}/similar?top_n=10` | Films aux genres les plus proches (cosinus TF-IDF) |
| POST | `/recommendations/new-user` | Nouvel utilisateur : films les plus populaires parmi les genres choisis |
| GET | `/genres` | Liste des genres acceptés par `new-user` |
| GET | `/moods` | Humeurs disponibles (`joyeux`, `frissons`, `aventure`, `emotion`, `reflexion`) et leurs genres |
| GET | `/metrics` | Résultats sur Validation (`docs/results/validation_metrics.json`) |
| GET | `/health` | État de l'API |

Erreurs : `404` utilisateur ou film inconnu ; `422` paramètre invalide (alpha hors de [0, 1], humeur ou genre inconnu).

### Format des réponses

`GET /recommendations/{user_id}` (les 4 premiers champs n'ont pas changé depuis la version de démonstration) :
```json
[
  {"movie_id": 1265, "title": "Groundhog Day (1993)", "genres": "Comedy|Fantasy|Romance", "score": 1.0,
   "collab_score": 1.0,
   "explanation": {"because_you_liked": "Big (1988)", "shared_genres": ["Comedy", "Fantasy", "Romance"],
                   "text": "Parce que vous avez aimé Big (1988) (Comedy, Fantasy, Romance)."}}
]
```
`collab_score` et `content_score` n'apparaissent que si le modèle correspondant est utilisé (selon `alpha`).

`GET /movies/{movie_id}/similar` : `movie_id`, `title`, `genres`, `score`.

`GET /movies/search` (sans score) :
```json
[
  {"movie_id": 2571, "title": "Matrix, The (1999)", "genres": "Action|Sci-Fi|Thriller"}
]
```

`POST /recommendations/new-user`, corps de la requête (`mood` optionnel) :
```json
{"genres": ["Sci-Fi", "Comedy"], "top_n": 10, "mood": "aventure"}
```
Réponse : même liste que les recommandations, avec une `explanation`.

`GET /metrics` : `ranking` (P@10, R@10, NDCG@10, couverture par modèle), `rating` (RMSE, MAE), `cold_start_movies`,
`new_users`, `diversity_mmr`, et `models` (nom, rmse, mae : `null` quand la métrique ne s'applique pas ; l'interface
doit alors afficher « non disponible »).

Le champ `genres` est une chaîne séparée par `|` : à découper côté frontend (`genres.split("|")`).

### Démo Streamlit

```bash
streamlit run frontend/app.py
```
Elle utilise aussi les vrais modèles (SVD et Content-Based).

## Frontend (React)

Dossier : `frontend/` (Vite + React + Tailwind). Page de présentation et **application reliée à la vraie API**.

### Lancer la démo complète

```bash
# Terminal 1, à la racine : l'API (vrais modèles, entraînés sur Train)
uvicorn backend.main:app --reload

# Terminal 2
cd frontend
npm install
npm run dev
```
Ouvrir http://localhost:5173. L'API est attendue sur http://localhost:8000 (modifiable avec la variable
`VITE_API_URL`) ; le CORS est autorisé pour les ports 5173 et 3000. Ne jamais commiter `node_modules` ni `dist`.

### Écrans (section « Essayer » et « Évaluation »)

| Écran | Fichier | Endpoint |
|---|---|---|
| Recommandations d'un utilisateur (1 à 610) : curseur α, humeur, diversité MMR, explication de chaque film | `LiveApp.jsx` | `GET /recommendations/{id}` |
| Recherche par titre et films similaires (aussi depuis une carte « Voir les films similaires ») | `LiveApp.jsx` | `GET /movies/search`, `GET /movies/{id}/similar` |
| Nouvel utilisateur (cold start) : choix des genres et de l'humeur | `LiveApp.jsx` | `POST /recommendations/new-user` |
| Résultats des modèles sur Validation (« non disponible » pour `null`) | `MetricsTable.jsx` | `GET /metrics` |
| Équipe (photos dans `frontend/public/team/`) | `Team.jsx` | — |

Chaque écran gère le chargement, l'API arrêtée (message) et la liste vide.

## Tests

```bash
python -m pytest tests -q
```

## Workflow Git

- Ne jamais pousser directement sur `main`.
- Une branche par tâche, nommée `prenom/sujet` (ex. `asma/features`, `eya/content`, `aziz/front`).
- Avant de commencer : `git checkout main`, `git pull`, puis `git checkout -b prenom/sujet`.
- Passer par une Pull Request relue par le chef de projet.
- Ne pas lancer les notebooks d'une autre personne sur sa branche : cela modifie le fichier.