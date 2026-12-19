"""
CineMatch-AI
Explication d'une recommandation
Auteur : Ahmed Aissa

Pour un film recommandé, on cherche parmi les films que l'utilisateur a aimés dans Train (note >= 4)
celui qui lui ressemble le plus (cosinus des vecteurs TF-IDF de genres), et les genres qu'ils partagent :
« Parce que vous avez aimé Matrix (Action, Sci-Fi) ».
S'il n'y a aucun genre en commun, la recommandation vient du collaboratif : on le dit.
"""

import numpy as np

from src.diversity import genre_matrix

LIKE = 4.0


def explain(movie_id, user_train, titles, genres_by_movie):
    """
    movie_id        : film recommandé
    user_train      : notes Train de l'utilisateur (colonnes movieId, rating, timestamp)
    titles          : {movieId: titre}
    genres_by_movie : {movieId: [genres]}
    """
    liked = user_train[user_train["rating"] >= LIKE]
    if liked.empty:
        liked = user_train
    target = set(genres_by_movie.get(movie_id, ()))
    if liked.empty or not target:
        return {"because_you_liked": None, "shared_genres": [],
                "text": "Film apprécié par des utilisateurs aux goûts proches des vôtres."}

    ids = liked["movieId"].astype(int).tolist()
    sims = genre_matrix(ids) @ genre_matrix([movie_id])[0]
    # plus proche en genres, puis mieux noté, puis plus récent
    order = np.lexsort((liked["timestamp"].to_numpy(), liked["rating"].to_numpy(), sims))[::-1]
    best = ids[order[0]]
    shared = [g for g in genres_by_movie.get(movie_id, ()) if g in set(genres_by_movie.get(best, ()))]
    if not shared:
        return {"because_you_liked": None, "shared_genres": [],
                "text": "Film apprécié par des utilisateurs aux goûts proches des vôtres."}
    return {"because_you_liked": titles.get(best), "shared_genres": shared,
            "text": f"Parce que vous avez aimé {titles.get(best)} ({', '.join(shared)})."}
