"""
CineMatch-AI
Moteur de recommandation utilisé par l'API et la démo
Auteur : Ahmed Aissa

Assemble les briques de src/ :
- collaborative.get_scores (PureSVD, rechargé depuis models/ par src/model_store.py) ;
- content_based.get_scores (TF-IDF sur les genres) ;
- hybrid : alpha × collaboratif + (1 − alpha) × content ;
- cold_start (nouvel utilisateur), mood (humeur), diversity (MMR), explain (« parce que vous avez aimé… »).

Les modèles servis sont ceux qui ont été évalués : entraînés sur Train uniquement. Les films déjà notés
dans Train par l'utilisateur ne sont jamais recommandés.
"""

from pathlib import Path

import pandas as pd

from src import collaborative, content_based, model_store
from src.cold_start import new_user_scores, weighted_popularity
from src.diversity import mmr_rerank
from src.explain import explain
from src.hybrid import hybrid_scores, normalize, top_n
from src.mood import filter_by_mood
from src.split import temporal_split

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW = PROJECT_ROOT / "data" / "raw"

# alpha retenu sur Validation (meilleur NDCG@10, 05_hybrid_alpha_ahmed.ipynb) : 1 = SVD seul.
# Le choix final est à confirmer en équipe avant l'évaluation sur Test (docs/criteres_succes.md).
DEFAULT_ALPHA = 1.0
DIVERSITY_LAMBDA = 0.8  # 08_cold_start_diversity_ahmed.ipynb : −1,9 % de NDCG, +10 % de diversité


class Recommender:
    def __init__(self, verbose=False):
        self.movies = pd.read_csv(RAW / "movies.csv")
        ratings = pd.read_csv(RAW / "ratings.csv")
        self.train, _validation, _test = temporal_split(ratings)
        model_store.load_or_train(verbose=verbose)

        self.movie_ids = self.movies["movieId"].astype(int).tolist()
        self.titles = dict(zip(self.movies["movieId"], self.movies["title"]))
        self.genres = {int(m): ([] if g == "(no genres listed)" else g.split("|"))
                       for m, g in zip(self.movies["movieId"], self.movies["genres"])}
        self.all_genres = sorted({g for gs in self.genres.values() for g in gs})
        self.popularity = weighted_popularity(self.train)
        self.train_by_user = {u: g for u, g in self.train.groupby("userId")}

    # ---------- utilisateurs connus ----------
    def is_known(self, user_id):
        return int(user_id) in self.train_by_user

    def candidates(self, user_id):
        seen = set(self.train_by_user[int(user_id)]["movieId"])
        return [m for m in self.movie_ids if m not in seen]

    def recommend(self, user_id, alpha=DEFAULT_ALPHA, n=10, mood=None, diversity=False):
        user_id = int(user_id)
        if not self.is_known(user_id):
            raise KeyError(user_id)
        cands = self.candidates(user_id)
        collab = normalize(collaborative.get_scores(user_id, cands)) if alpha > 0 else {}
        content = normalize(content_based.get_scores(user_id, cands)) if alpha < 1 else {}
        scores = hybrid_scores(collab, content, alpha)
        if mood:
            scores = filter_by_mood(scores, mood, self.genres)
        ranked = mmr_rerank(scores, n=n, lam=DIVERSITY_LAMBDA) if diversity else top_n(scores, n)
        user_train = self.train_by_user[user_id]
        return [self._item(m, s, collab=collab.get(m), content=content.get(m),
                           explanation=explain(m, user_train, self.titles, self.genres))
                for m, s in ranked]

    # ---------- nouvel utilisateur ----------
    def recommend_new_user(self, genres, n=10, mood=None):
        unknown = [g for g in genres if g not in self.all_genres]
        if not genres or unknown:
            raise ValueError(unknown)
        scores = {m: s for m, s in new_user_scores(genres, self.movie_ids, self.popularity).items() if s > 0}
        if mood:
            scores = filter_by_mood(scores, mood, self.genres)
        out = []
        for m, s in top_n(scores, n):
            shared = [g for g in self.genres[m] if g in genres]
            out.append(self._item(m, s, explanation={
                "because_you_liked": None, "shared_genres": shared,
                "text": f"Parmi les films les mieux notés en {', '.join(shared)}."}))
        return out

    # ---------- films ----------
    def similar(self, movie_id, n=10):
        movie_id = int(movie_id)
        if movie_id not in self.titles:
            raise KeyError(movie_id)
        row = content_based.movie_id_to_index[movie_id]
        sims = (content_based.tfidf_matrix @ content_based.tfidf_matrix[row].T).toarray().ravel()
        # à similarité égale, le film le plus populaire (Train) passe devant
        pop = pd.Series(self.movie_ids).map(self.popularity).fillna(0).to_numpy()
        order = sorted(range(len(self.movie_ids)), key=lambda i: (sims[content_based.movie_id_to_index[self.movie_ids[i]]], pop[i]),
                       reverse=True)
        out = []
        for i in order:
            m = self.movie_ids[i]
            if m != movie_id:
                out.append(self._item(m, float(sims[content_based.movie_id_to_index[m]])))
            if len(out) == n:
                break
        return out

    def search(self, query, limit=20):
        found = self.movies[self.movies["title"].str.contains(query, case=False, regex=False)]
        found = found.assign(pop=found["movieId"].map(self.popularity).fillna(0)).sort_values("pop", ascending=False)
        return [{"movie_id": int(r.movieId), "title": r.title, "genres": r.genres} for r in found.head(limit).itertuples()]

    def _item(self, movie_id, score, collab=None, content=None, explanation=None):
        item = {"movie_id": int(movie_id), "title": self.titles[movie_id],
                "genres": "|".join(self.genres[movie_id]) or "(no genres listed)", "score": round(float(score), 4)}
        if collab is not None:
            item["collab_score"] = round(float(collab), 4)
        if content is not None:
            item["content_score"] = round(float(content), 4)
        if explanation is not None:
            item["explanation"] = explanation
        return item
