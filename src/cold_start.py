"""
CineMatch-AI
Démarrage à froid (cold start) : recommandations pour un nouvel utilisateur
Auteur : Ahmed Aissa

Un nouvel utilisateur n'a aucune note : ni le SVD ni le Content-Based ne peuvent l'utiliser.
On lui demande les genres qu'il aime, puis on recommande les films les plus populaires parmi ceux
qui ont au moins un de ces genres (méthode "filter").

La popularité est calculée sur Train par une moyenne pondérée (m = 50) : un film noté 5/5 par une
seule personne ne passe pas devant un classique noté par 300 personnes.

Choix (08_cold_start_diversity_ahmed.ipynb, Validation, nouveaux utilisateurs simulés) :
- "popularity" (sans les genres) a le meilleur NDCG@10 (0,0325), mais ignore le choix de l'utilisateur
  et recommande les mêmes 10 films à tout le monde (couverture 0,1 %) ;
- "filter" perd 4 % de NDCG (0,0313) mais respecte les genres choisis et couvre 4,5 fois plus de films ;
- "product" (popularité × proximité de genres) est nettement moins bon (0,0205).
On retient "filter" : l'écart de NDCG est faible et c'est le seul qui répond à la demande de l'utilisateur.
"""

import numpy as np
import pandas as pd

from src import content_based

M = 50


def weighted_popularity(train, m=M):
    """Moyenne pondérée calculée sur Train : (n / (n + m)) × moyenne_film + (m / (n + m)) × moyenne_globale."""
    c = train["rating"].mean()
    stats = train.groupby("movieId")["rating"].agg(["count", "mean"])
    return (stats["count"] / (stats["count"] + m)) * stats["mean"] + (m / (stats["count"] + m)) * c


def genre_query_vector(genres):
    """Vecteur TF-IDF d'une liste de genres choisis, dans le même espace que les films."""
    text = content_based.clean_genres("|".join(genres))
    return content_based.tfidf.transform([text])


def genre_affinity(genres, movie_ids):
    """Cosinus entre les genres choisis et chaque film (0 si film inconnu ou sans genre)."""
    q = genre_query_vector(genres)
    rows = [content_based.movie_id_to_index.get(int(m)) for m in movie_ids]
    out = np.zeros(len(rows))
    ok = [i for i, r in enumerate(rows) if r is not None]
    if ok and q.nnz:
        sims = (content_based.tfidf_matrix[[rows[i] for i in ok]] @ q.T).toarray().ravel()
        out[ok] = sims
    return out


def new_user_scores(genres, movie_ids, popularity, method="filter"):
    """Scores entre 0 et 1 pour un nouvel utilisateur qui a choisi `genres`.

    method :
    - "popularity" : popularité seule, sans tenir compte des genres (référence) ;
    - "filter"     : popularité, seulement parmi les films d'au moins un genre choisi (retenue) ;
    - "product"    : popularité normalisée × proximité de genres.
    """
    movie_ids = list(movie_ids)
    pop = pd.Series(movie_ids).map(popularity).fillna(popularity.min()).to_numpy(dtype=float)
    lo, hi = pop.min(), pop.max()
    pop = (pop - lo) / (hi - lo) if hi > lo else np.zeros_like(pop)
    if method == "popularity":
        score = pop
    elif method == "filter":
        score = np.where(genre_affinity(genres, movie_ids) > 0, pop, 0.0)
    elif method == "product":
        score = pop * genre_affinity(genres, movie_ids)
    else:
        raise ValueError(f"Méthode inconnue : {method}")
    return dict(zip(movie_ids, score.tolist()))
