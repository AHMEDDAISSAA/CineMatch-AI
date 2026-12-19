"""Tests de src/collaborative.py.

Petits exemples calculés à la main (sans données), puis vérifications de get_scores sur MovieLens
(ignorées si data/raw/ratings.csv est absent).
"""

import math
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.collaborative import RATINGS_PATH, CollaborativeSVD, fit_biases, get_scores  # noqa: E402


def close(a, b, tol=1e-9):
    return math.isclose(a, b, abs_tol=tol)


def test_biases_hand_example():
    # mu = (5 + 3 + 4) / 3 = 4
    # b_film(1) = ((5-4) + (4-4)) / 2 = 0.5 ; b_film(2) = (3-4) / 1 = -1
    # b_user(1) = ((5-4-0.5) + (3-4+1)) / 2 = 0.25 ; b_user(2) = (4-4-0.5) / 1 = -0.5
    train = pd.DataFrame({"userId": [1, 1, 2], "movieId": [1, 2, 1], "rating": [5.0, 3.0, 4.0]})
    mu, b_user, b_item = fit_biases(train, reg_user=0, reg_item=0)
    assert close(mu, 4.0)
    assert close(b_item[1], 0.5) and close(b_item[2], -1.0)
    assert close(b_user[1], 0.25) and close(b_user[2], -0.5)


def test_regularization_shrinks_rare_items():
    # Film 2 n'a qu'une note : avec reg_item = 1, son biais passe de -1 à -1 / (1 + 1) = -0.5
    train = pd.DataFrame({"userId": [1, 1, 2], "movieId": [1, 2, 1], "rating": [5.0, 3.0, 4.0]})
    _, _, b_item = fit_biases(train, reg_user=0, reg_item=1)
    assert close(b_item[2], -0.5)


def _two_groups():
    # Groupe A (users 1-3) aime les films 10 et 11 ; groupe B (users 4-6) aime 20 et 21.
    # L'utilisateur 7 n'a vu que le film 10 : il ressemble au groupe A.
    rows = []
    for u in (1, 2, 3):
        rows += [(u, 10, 5.0), (u, 11, 5.0), (u, 20, 1.0)]
    for u in (4, 5, 6):
        rows += [(u, 20, 5.0), (u, 21, 5.0), (u, 10, 1.0)]
    rows.append((7, 10, 5.0))
    return pd.DataFrame(rows, columns=["userId", "movieId", "rating"])


def test_pure_svd_recommends_like_similar_users():
    model = CollaborativeSVD(n_factors=2, residual=False).fit(_two_groups())
    s = dict(zip([11, 20, 21], model.scores(7, [11, 20, 21])))
    assert s[11] > s[21], "le film du groupe A doit passer devant celui du groupe B"


def test_rating_model_predicts_within_scale():
    # Régularisation 5 (comme les réglages retenus) : sans elle, les deux notes saturent à 5 et sont égales
    model = CollaborativeSVD(n_factors=2, residual=True, reg_user=5, reg_item=5).fit(_two_groups())
    pred = model.predict([7, 7, 999], [11, 21, 10])  # 999 : utilisateur inconnu -> baseline
    assert all(0.5 <= p <= 5.0 for p in pred)
    assert pred[0] > pred[1], "l'utilisateur 7 doit préférer le film 11 au film 21"


def test_pure_svd_refuses_rating_prediction():
    model = CollaborativeSVD(n_factors=2, residual=False).fit(_two_groups())
    with pytest.raises(ValueError):
        model.predict([7], [11])


needs_data = pytest.mark.skipif(not RATINGS_PATH.exists(), reason="data/raw/ratings.csv absent")


@needs_data
def test_get_scores_range_and_excludes_train():
    from src.collaborative import _ranking_model

    seen = _ranking_model().seen[1]
    candidates = list(seen)[:5] + [1, 2, 3, 296, 2571, 4973]
    scores = get_scores(1, candidates)
    assert scores, "des scores doivent être renvoyés"
    assert all(0.0 <= s <= 1.0 for s in scores.values())
    assert not set(scores) & seen, "un film déjà noté dans Train a été renvoyé"


@needs_data
def test_get_scores_unknown_user_and_empty():
    scores = get_scores(999999, [1, 2, 3])
    assert set(scores) == {1, 2, 3} and all(0.0 <= s <= 1.0 for s in scores.values())
    assert get_scores(1, []) == {}
