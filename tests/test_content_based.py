import sys
from pathlib import Path

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import content_based  # noqa: E402


def test_genres_are_single_tokens_and_empty_marker_is_removed():
    genres = pd.Series(
        ["Sci-Fi", "Film-Noir", "(no genres listed)", None]
    )

    assert content_based._normalize_genres(genres).tolist() == [
        "scifi",
        "filmnoir",
        "",
        "",
    ]


def test_tags_at_or_after_last_train_rating_do_not_affect_scores(monkeypatch):
    movie_ids = [1, 2, 3, 4]
    monkeypatch.setattr(
        content_based,
        "train",
        pd.DataFrame(
            [{"userId": 10, "movieId": 1, "rating": 5.0, "timestamp": 20}]
        ),
    )
    monkeypatch.setattr(
        content_based,
        "movie_id_to_index",
        {movie_id: index for index, movie_id in enumerate(movie_ids)},
    )
    monkeypatch.setattr(
        content_based,
        "tfidf_matrix",
        TfidfVectorizer().fit_transform(["scifi", "drama", "drama", "drama"]),
    )
    monkeypatch.setattr(
        content_based,
        "tags",
        pd.DataFrame(
            [
                {"movieId": 1, "tag": "spaceship", "timestamp": 10},
                {"movieId": 2, "tag": "spaceship", "timestamp": 19},
                {"movieId": 3, "tag": "spaceship", "timestamp": 21},
                {"movieId": 4, "tag": "spaceship", "timestamp": 20},
            ]
        ),
    )

    scores = content_based.get_genres_tags_scores(10, [2, 3, 4])

    assert scores[2] > scores[3]
    assert scores[2] > scores[4]


def test_get_scores_is_genres_only():
    # Version retenue sur Validation (notebooks/03_content_based.ipynb) : genres seuls
    candidates = [1, 2, 3, 296, 2571]
    assert content_based.get_scores(1, candidates) == content_based.get_genres_only_scores(1, candidates)
