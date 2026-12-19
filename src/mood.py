"""
CineMatch-AI
Recommandation selon l'humeur (Mood-Based)
Auteur : Ahmed Aissa

L'utilisateur choisit une humeur ; on ne garde, dans ses recommandations, que les films dont au moins
un genre correspond à cette humeur. Le classement à l'intérieur reste celui du modèle (SVD, hybride).

Limite : la correspondance humeur -> genres est un choix de conception, pas un résultat appris. Il n'y a
pas de donnée « humeur » dans MovieLens, donc pas de métrique pour l'évaluer.
"""

MOODS = {
    "joyeux": {"label": "Envie de rire, bonne humeur", "genres": ["Comedy", "Animation", "Children", "Musical"]},
    "frissons": {"label": "Envie d'avoir peur, de suspense", "genres": ["Horror", "Thriller"]},
    "aventure": {"label": "Envie d'action et d'évasion", "genres": ["Action", "Adventure", "Sci-Fi", "Fantasy", "Western"]},
    "emotion": {"label": "Envie d'être ému", "genres": ["Drama", "Romance"]},
    "reflexion": {"label": "Envie de réfléchir, d'enquêter", "genres": ["Documentary", "Crime", "Mystery", "Film-Noir", "War"]},
}


def mood_genres(mood):
    if mood not in MOODS:
        raise ValueError(f"Humeur inconnue : {mood}. Choix possibles : {', '.join(MOODS)}")
    return set(MOODS[mood]["genres"])


def filter_by_mood(scores, mood, genres_by_movie):
    """Garde les films ({movieId: score}) dont au moins un genre correspond à l'humeur."""
    wanted = mood_genres(mood)
    return {m: s for m, s in scores.items() if wanted & set(genres_by_movie.get(m, ()))}
