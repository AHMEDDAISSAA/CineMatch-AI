# Conventions du projet CineMatch-AI

## Données
- Dataset : **MovieLens Latest Small** (`movies.csv`, `ratings.csv`, `tags.csv`, `links.csv`), à placer dans `data/raw/`.
- Identifiants : `userId` et `movieId` en `int64` partout.
- Fichiers préparés (dans `data/processed/`, produits par Asma) :
  `movies_content.csv`, `ratings_cf.csv`, `train.csv`, `validation.csv`, `test.csv`, `features_supervised.csv`, `user_genre_matrix.csv`.

## Protocole d'évaluation
- Split temporel proportionnel par utilisateur : 80 % des notes les plus anciennes en Train, 10 % suivantes en Validation, 10 % les plus récentes en Test.
- Latest Small : tous les utilisateurs ont au moins 20 notes. Par garde-fou, les utilisateurs ayant moins de 3 notes restent intégralement dans Train.
- Tri temporel : les notes sont triées par `userId`, `timestamp`, puis `movieId` pour départager les timestamps identiques.
- Contrôle chronologique : aucun dépassement n'est autorisé entre les ensembles (`max(Train) <= min(Validation) <= min(Test)`). Les égalités de timestamp sont autorisées, car plusieurs notes peuvent avoir été enregistrées dans la même seconde.
- Métriques : RMSE, MAE, Precision@10, Recall@10, NDCG@10.

## Règles anti Data Leakage
1. Le Test n'est jamais utilisé pour entraîner ni pour choisir un paramètre.
2. Les statistiques basées sur les notes sont calculées uniquement sur Train.
3. `alpha` du modèle hybride est réglé uniquement sur Validation.

## Interface des modèles (pour le moteur hybride)
Chaque modèle expose une fonction :

    get_scores(user_id, movie_ids) -> dict {movieId: score}

Les scores sont **normalisés entre 0 et 1**.

## Code
- Un fichier par modèle dans `src/` : `content_based.py`, `collaborative.py`, `evaluation.py`, `hybrid.py`.
- Notebooks : `01_data_analysis.ipynb`, `02_data_preprocessing.ipynb`, etc.
- Version de Python : **3.14** (3.14.2 pour toutes les exécutions de référence des notebooks et des tests). Créer le `.venv` avec cette version.

## Git
- Jamais de push direct sur `main`.
- Une branche par tâche : `prenom/sujet` (ex. `asma/eda`).
- Pull Request relue par Ahmed avant fusion.
- Messages de commit clairs, en une ligne.