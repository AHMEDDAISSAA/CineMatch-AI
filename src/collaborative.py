"""
CineMatch-AI
Collaborative Filtering : baseline par biais, puis SVD
Auteur : Aziz Jomaa

Tout est appris sur le Train du split temporel (src/split.py), jamais sur Validation ni Test.

Deux modèles, deux usages :
- prédire une note  : moyenne globale + biais utilisateur + biais film, puis SVD sur ce qui reste
                      (les « résidus ») -> mesuré avec RMSE / MAE ;
- classer des films : SVD de la matrice des notes elle-même (« PureSVD »), qui capte à la fois
                      ce que l'utilisateur aime et ce que les gens regardent -> mesuré avec
                      Precision@10 / Recall@10 / NDCG@10.
Les hyperparamètres ci-dessous ont été choisis sur Validation dans notebooks/04_collaborative_svd.ipynb.

Interface commune (docs/conventions.md) :
    get_scores(user_id, movie_ids) -> {movieId: score}, score entre 0 et 1
"""

from pathlib import Path

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from scipy.sparse.linalg import svds

try:
    from .split import temporal_split
except ImportError:
    from src.split import temporal_split

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RATINGS_PATH = PROJECT_ROOT / "data" / "raw" / "ratings.csv"

# Hyperparamètres retenus sur Validation (notebooks/04_collaborative_svd.ipynb)
REG_USER = 5           # régularisation du biais utilisateur  (RMSE Validation)
REG_ITEM = 5           # régularisation du biais film         (RMSE Validation)
RATING_FACTORS = 20    # facteurs du SVD qui prédit la note   (RMSE Validation)
RANKING_FACTORS = 12   # facteurs du SVD qui classe les films (NDCG@10 Validation)
SEED = 42


# --------------------------------------------------
# 1. Baseline par biais
# --------------------------------------------------

def fit_biases(train, reg_user=REG_USER, reg_item=REG_ITEM):
    """Moyenne globale + biais film + biais utilisateur, régularisés.

    b_film = somme(note - mu) / (n_film + reg_item)
    b_user = somme(note - mu - b_film) / (n_user + reg_user)
    La régularisation ramène vers 0 le biais des films ou des utilisateurs avec peu de notes :
    un film noté une seule fois 5/5 n'est pas forcément un chef-d'œuvre.
    """
    mu = train["rating"].mean()
    dev = train["rating"] - mu
    item = dev.groupby(train["movieId"]).agg(["sum", "count"])
    b_item = item["sum"] / (item["count"] + reg_item)

    dev_user = dev - train["movieId"].map(b_item)
    user = dev_user.groupby(train["userId"]).agg(["sum", "count"])
    b_user = user["sum"] / (user["count"] + reg_user)
    return mu, b_user, b_item


# --------------------------------------------------
# 2. Modèle SVD
# --------------------------------------------------

class CollaborativeSVD:
    """SVD tronqué d'une matrice creuse utilisateurs x films construite sur Train.

    residual=True  : SVD des résidus (note - baseline) -> prédiction de note.
    residual=False : SVD des notes brutes (PureSVD)     -> classement de films.
    """

    def __init__(self, n_factors=RATING_FACTORS, residual=True, reg_user=REG_USER, reg_item=REG_ITEM):
        self.n_factors = n_factors
        self.residual = residual
        self.reg_user = reg_user
        self.reg_item = reg_item

    def fit(self, train):
        train = train[["userId", "movieId", "rating"]].astype({"userId": "int64", "movieId": "int64"})
        self.mu, self.b_user, self.b_item = fit_biases(train, self.reg_user, self.reg_item)

        self.users = pd.Index(np.sort(train["userId"].unique()))
        self.items = pd.Index(np.sort(train["movieId"].unique()))
        rows = self.users.get_indexer(train["userId"])
        cols = self.items.get_indexer(train["movieId"])

        values = train["rating"].to_numpy(dtype=float)
        if self.residual:
            values = values - self._baseline(train["userId"], train["movieId"])
        self.matrix = csr_matrix((values, (rows, cols)), shape=(len(self.users), len(self.items)))

        k = min(self.n_factors, min(self.matrix.shape) - 1)
        rng = np.random.default_rng(SEED)
        v0 = rng.random(min(self.matrix.shape))  # départ fixe : résultats reproductibles
        u, s, vt = svds(self.matrix, k=k, v0=v0)
        order = np.argsort(s)[::-1]
        self.user_factors = u[:, order] * s[order]   # U·Σ
        self.item_factors = vt[order].T              # V

        self.seen = train.groupby("userId")["movieId"].agg(set).to_dict()
        # Popularité (moyenne pondérée, comme dans 05_hybrid_alpha_ahmed) : repli utilisateur inconnu
        stats = train.groupby("movieId")["rating"].agg(["count", "mean"])
        m = 50
        self.popularity = (stats["count"] * stats["mean"] + m * self.mu) / (stats["count"] + m)
        return self

    def _baseline(self, user_ids, movie_ids):
        bu = pd.Series(user_ids).map(self.b_user).fillna(0.0).to_numpy()
        bi = pd.Series(movie_ids).map(self.b_item).fillna(0.0).to_numpy()
        return self.mu + bu + bi

    def _interaction(self, user_ids, movie_ids):
        """Produit scalaire facteurs utilisateur · facteurs film (0 si l'un des deux est inconnu)."""
        r = self.users.get_indexer(pd.Series(user_ids))
        c = self.items.get_indexer(pd.Series(movie_ids))
        out = np.zeros(len(r))
        ok = (r >= 0) & (c >= 0)
        out[ok] = np.einsum("ij,ij->i", self.user_factors[r[ok]], self.item_factors[c[ok]])
        return out

    def predict(self, user_ids, movie_ids):
        """Note prédite, bornée à [0.5, 5]. N'a de sens que pour residual=True."""
        if not self.residual:
            raise ValueError("PureSVD sert à classer, pas à prédire une note : utiliser residual=True")
        pred = self._baseline(user_ids, movie_ids) + self._interaction(user_ids, movie_ids)
        return np.clip(pred, 0.5, 5.0)

    def scores(self, user_id, movie_ids):
        """Scores bruts de classement pour un utilisateur (plus grand = mieux)."""
        movie_ids = np.asarray(list(movie_ids), dtype="int64")
        users = np.full(len(movie_ids), int(user_id))
        if self.residual:
            return self.predict(users, movie_ids)
        return self._interaction(users, movie_ids)


# --------------------------------------------------
# 3. Interface commune : get_scores
# --------------------------------------------------

_model = None


def _ranking_model():
    """Modèle de classement, entraîné une seule fois (au premier appel) sur Train."""
    global _model
    if _model is None:
        train, _validation, _test = temporal_split(pd.read_csv(RATINGS_PATH))
        _model = CollaborativeSVD(n_factors=RANKING_FACTORS, residual=False).fit(train)
    return _model


def set_ranking_model(model):
    """Utilise un modèle déjà entraîné (chargé depuis le disque par src/model_store.py)."""
    global _model
    _model = model


def _min_max(values):
    lo, hi = values.min(), values.max()
    if hi == lo:
        return np.zeros_like(values)
    return (values - lo) / (hi - lo)


def get_scores(user_id, movie_ids) -> dict:
    """Scores collaboratifs entre 0 et 1 pour les films candidats.

    - Les films déjà notés dans Train ne sont jamais renvoyés.
    - Utilisateur inconnu de Train : repli sur la popularité (moyenne pondérée calculée sur Train).
    - Film inconnu de Train : score brut 0 pour PureSVD (personne ne l'a vu), donc en bas du classement.
    - Scores ramenés entre 0 et 1 (min-max) sur les candidats de l'appel.
    """
    model = _ranking_model()
    user_id = int(user_id)
    seen = model.seen.get(user_id, set())
    eligible = [int(m) for m in movie_ids if int(m) not in seen]
    if not eligible:
        return {}

    if user_id in model.seen:
        raw = model.scores(user_id, eligible)
    else:
        raw = pd.Series(eligible).map(model.popularity).fillna(model.mu).to_numpy()
    return dict(zip(eligible, _min_max(np.asarray(raw, dtype=float)).tolist()))
