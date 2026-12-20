"""
CineMatch-AI
Diversité des recommandations : reclassement MMR (Maximal Marginal Relevance)
Auteur : Ahmed Aissa

Problème : le top 10 du SVD contient souvent des films très proches (mêmes genres).
MMR choisit les films un par un : à chaque étape, on prend le film qui maximise

    lam × score(film) − (1 − lam) × similarité maximale avec les films déjà choisis

- lam = 1 : aucun changement (classement d'origine) ;
- lam plus petit : on accepte de perdre un peu de score pour varier les genres.
La similarité entre deux films est le cosinus de leurs vecteurs TF-IDF de genres (src/content_based.py).
"""

import numpy as np

from src import content_based


def genre_matrix(movie_ids):
    """Vecteurs TF-IDF des genres (lignes normées), un par film ; vecteur nul si film inconnu."""
    rows = [content_based.movie_id_to_index.get(int(m)) for m in movie_ids]
    known = [r for r in rows if r is not None]
    dense = np.zeros((len(rows), content_based.tfidf_matrix.shape[1]))
    if known:
        block = content_based.tfidf_matrix[known].toarray()
        dense[[i for i, r in enumerate(rows) if r is not None]] = block
    return dense


def mmr_rerank(scores, n=10, lam=0.8, pool=50):
    """Top n diversifié parmi les `pool` meilleurs films selon `scores` ({movieId: score})."""
    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)[:pool]
    if lam >= 1 or len(ranked) <= 1:
        return ranked[:n]
    ids = [m for m, _ in ranked]
    rel = np.array([s for _, s in ranked], dtype=float)
    sim = genre_matrix(ids)
    sim = sim @ sim.T
    chosen, left = [], list(range(len(ids)))
    while left and len(chosen) < n:
        if chosen:
            redundancy = sim[np.ix_(left, chosen)].max(axis=1)
        else:
            redundancy = np.zeros(len(left))
        best = left[int(np.argmax(lam * rel[left] - (1 - lam) * redundancy))]
        chosen.append(best)
        left.remove(best)
    return [(ids[i], float(rel[i])) for i in chosen]


def intra_list_diversity(movie_ids):
    """1 − similarité moyenne (genres) entre les films d'une liste : 0 = tous identiques."""
    if len(movie_ids) < 2:
        return 0.0
    v = genre_matrix(movie_ids)
    sim = v @ v.T
    upper = sim[np.triu_indices(len(movie_ids), k=1)]
    return float(1 - upper.mean())
