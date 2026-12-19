"""Tests de l'API (backend/main.py) et des briques du moteur (cold start, mood, diversité, explication).

Ignorés si data/raw/ est absent.
"""

import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

pytestmark = pytest.mark.skipif(not (ROOT / "data" / "raw" / "ratings.csv").exists(),
                                reason="data/raw/ratings.csv absent")


@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient

    from backend.main import app
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def train():
    from src.split import temporal_split
    return temporal_split(pd.read_csv(ROOT / "data" / "raw" / "ratings.csv"))[0]


def test_recommendations_exclude_train_and_are_scored(client, train):
    recs = client.get("/recommendations/1?top_n=10").json()
    assert len(recs) == 10
    seen = set(train.loc[train["userId"] == 1, "movieId"])
    assert not {r["movie_id"] for r in recs} & seen, "un film déjà noté dans Train a été recommandé"
    assert all(0.0 <= r["score"] <= 1.0 for r in recs)
    assert [r["score"] for r in recs] == sorted((r["score"] for r in recs), reverse=True)
    assert all({"movie_id", "title", "genres", "score", "explanation"} <= r.keys() for r in recs)


def test_invalid_requests(client):
    assert client.get("/recommendations/999999").status_code == 404
    assert client.get("/recommendations/1?alpha=1.5").status_code == 422
    assert client.get("/recommendations/1?mood=inconnue").status_code == 422
    assert client.get("/movies/999999999/similar").status_code == 404
    assert client.post("/recommendations/new-user", json={"genres": ["PasUnGenre"]}).status_code == 422
    assert client.post("/recommendations/new-user", json={"genres": []}).status_code == 422


def test_mood_keeps_only_matching_genres(client):
    from src.mood import MOODS
    wanted = set(MOODS["frissons"]["genres"])
    recs = client.get("/recommendations/1?mood=frissons").json()
    assert recs and all(wanted & set(r["genres"].split("|")) for r in recs)


def test_new_user_respects_chosen_genres(client):
    recs = client.post("/recommendations/new-user", json={"genres": ["Documentary"], "top_n": 5}).json()
    assert len(recs) == 5 and all("Documentary" in r["genres"] for r in recs)


def test_similar_search_metrics(client):
    sim = client.get("/movies/1/similar?top_n=5").json()
    assert len(sim) == 5 and 1 not in {r["movie_id"] for r in sim}
    assert any("Matrix" in r["title"] for r in client.get("/movies/search?q=matrix").json())
    metrics = client.get("/metrics").json()
    assert metrics["split"] == "validation" and metrics["ranking"] and metrics["models"]


def test_mmr_without_diversity_keeps_order():
    from src.diversity import mmr_rerank
    scores = {1: 0.9, 2: 0.8, 3: 0.7}
    assert mmr_rerank(scores, n=3, lam=1.0) == [(1, 0.9), (2, 0.8), (3, 0.7)]


def test_mmr_breaks_genre_duplicates():
    # 1 et 3114 (Toy Story 1 et 2) ont exactement les mêmes genres ; 296 (Pulp Fiction) est différent
    from src.diversity import mmr_rerank
    picked = [m for m, _ in mmr_rerank({1: 1.0, 3114: 0.95, 296: 0.9}, n=2, lam=0.5)]
    assert picked == [1, 296]


def test_explanation_points_to_closest_liked_movie():
    from src.explain import explain
    user = pd.DataFrame({"movieId": [1, 296], "rating": [5.0, 4.5], "timestamp": [1, 2]})
    titles = {1: "Toy Story", 296: "Pulp Fiction", 3114: "Toy Story 2"}
    genres = {1: ["Animation", "Comedy"], 296: ["Crime", "Drama"], 3114: ["Animation", "Comedy"]}
    out = explain(3114, user, titles, genres)
    assert out["because_you_liked"] == "Toy Story" and out["shared_genres"] == ["Animation", "Comedy"]
