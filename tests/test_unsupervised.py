import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.unsupervised import load_user_genre_data  # noqa: E402


def test_derived_user_genre_matrix_uses_train_ratings_only(tmp_path):
    raw_dir = tmp_path / "data" / "raw"
    raw_dir.mkdir(parents=True)
    (tmp_path / "data" / "processed").mkdir()

    pd.DataFrame(
        [
            {"movieId": 1, "genres": "Action"},
            {"movieId": 2, "genres": "Drama"},
            {"movieId": 3, "genres": "Comedy"},
            {"movieId": 4, "genres": "Thriller"},
            {"movieId": 5, "genres": "Western"},
        ]
    ).to_csv(raw_dir / "movies.csv", index=False)
    pd.DataFrame(
        [
            {
                "userId": user_id,
                "movieId": movie_id,
                "rating": 4.0,
                "timestamp": movie_id,
            }
            for user_id in range(1, 4)
            for movie_id in range(1, 6)
        ]
    ).to_csv(raw_dir / "ratings.csv", index=False)

    matrix, _, _, source, _ = load_user_genre_data(tmp_path)

    assert matrix["userId"].tolist() == [1, 2, 3]
    assert set(matrix.columns) == {
        "userId",
        "Action",
        "Drama",
        "Comedy",
        "Thriller",
    }
    assert "Western" not in matrix.columns
    assert "derived fallback" in source
