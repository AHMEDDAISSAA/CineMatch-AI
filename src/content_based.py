
"""
CineMatch-AI
Content-Based Filtering
Author: Eya Hmad

User profiles are built exclusively from the temporal Train split.
Tags are filtered using each user's last Train rating timestamp.
"""

from pathlib import Path

import numpy as np
import pandas as pd

from scipy.sparse import csr_matrix, hstack, vstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

try:
    from .split import temporal_split
except ImportError:
    from src.split import temporal_split


# --------------------------------------------------
# 1. Load datasets
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]

MOVIES_PATH = PROJECT_ROOT / "data" / "raw" / "movies.csv"
RATINGS_PATH = PROJECT_ROOT / "data" / "raw" / "ratings.csv"
TAGS_PATH = PROJECT_ROOT / "data" / "raw" / "tags.csv"

movies = pd.read_csv(MOVIES_PATH)
tags = pd.read_csv(TAGS_PATH)

# Temporal split: Train only for user profiles
train, _validation, _test = temporal_split(
    pd.read_csv(RATINGS_PATH)
)

# Required columns
required_movie_columns = {"movieId", "genres"}
required_train_columns = {
    "userId", "movieId", "rating", "timestamp"
}
required_tag_columns = {"movieId", "tag", "timestamp"}

if not required_movie_columns.issubset(movies.columns):
    raise ValueError(
        "movies.csv must contain movieId and genres"
    )

if not required_train_columns.issubset(train.columns):
    raise ValueError(
        "Train split must contain userId, movieId, rating and timestamp"
    )

if not required_tag_columns.issubset(tags.columns):
    raise ValueError(
        "tags.csv must contain movieId, tag and timestamp"
    )

# Normalize identifiers
movies["movieId"] = movies["movieId"].astype("int64")
train["userId"] = train["userId"].astype("int64")
train["movieId"] = train["movieId"].astype("int64")
tags["movieId"] = tags["movieId"].astype("int64")

# Normalize timestamps
train["timestamp"] = pd.to_numeric(
    train["timestamp"], errors="raise"
)
tags["timestamp"] = pd.to_numeric(
    tags["timestamp"], errors="raise"
)


# --------------------------------------------------
# 2. Prepare movie content
# --------------------------------------------------

def clean_genres(genres):
    """
    Convert each genre into a single TF-IDF token.

    Examples:
    Sci-Fi -> scifi
    Film-Noir -> filmnoir
    (no genres listed) -> ""
    """

    if pd.isna(genres):
        return ""

    genres = str(genres).strip()

    if not genres or genres.lower() == "(no genres listed)":
        return ""

    cleaned_genres = []

    for genre in genres.split("|"):
        genre = genre.strip().lower()
        genre = genre.replace("-", "")

        if genre:
            cleaned_genres.append(genre)

    return " ".join(cleaned_genres)


# Normalize genres
movies["content_text"] = movies["genres"].apply(clean_genres)


def _normalize_genres(genres: pd.Series) -> pd.Series:
    """
    Normalize a pandas Series of genres.
    """
    return genres.apply(clean_genres)


# Remove duplicate movie IDs
movies = movies.drop_duplicates(subset="movieId")
movies = movies.reset_index(drop=True)

# TF-IDF representation
tfidf = TfidfVectorizer()
tfidf_matrix = tfidf.fit_transform(movies["content_text"])

# Map movie IDs to matrix positions
movie_id_to_index = {
    int(movie_id): index
    for index, movie_id in enumerate(movies["movieId"])
}


# --------------------------------------------------
# 3. Generate user recommendations
# --------------------------------------------------

def _get_scores(user_id, movie_ids, include_tags: bool, tag_weight: float = 1.0) -> dict:
    """
    Calculate Content-Based scores for candidate movies.

    Rules:
    - User profiles use TRAIN ratings only.
    - Tags must be strictly older than the user's
      last TRAIN rating.
    - Already-rated movies are excluded.
    - Unknown users and movies are handled safely.
    - Similarities are calculated only for candidates.
    - tag_weight multiplies the tag block before the cosine
      (1.0 = same weight as genres).
    """

    user_id = int(user_id)
    candidates = [int(movie_id) for movie_id in movie_ids]

    # Get user's TRAIN ratings
    user_train = train[
        train["userId"] == user_id
    ].copy()

    if user_train.empty:
        return {}

    # IMPORTANT:
    # Determine the last Train timestamp BEFORE filtering
    # movies not present in movies.csv.
    last_train_rating = user_train["timestamp"].max()

    # Exclude all movies already rated in Train
    rated_movie_ids = set(
        user_train["movieId"].astype(int)
    )

    # Keep rated movies available in movies.csv
    user_train = user_train[
        user_train["movieId"].isin(movie_id_to_index)
    ]

    if user_train.empty:
        return {}

    # Build weighted user profile
    profile_weights = (
        user_train["rating"].astype(float).to_numpy()
    )

    profile_weights = np.maximum(profile_weights, 0)

    if profile_weights.sum() == 0:
        profile_weights = np.ones(len(user_train))

    profile_weights = (
        profile_weights / profile_weights.sum()
    )

    rated_indices = [
        movie_id_to_index[int(movie_id)]
        for movie_id in user_train["movieId"]
    ]

    # Genre profile
    user_profile = (
        tfidf_matrix[rated_indices]
        .multiply(profile_weights[:, np.newaxis])
        .sum(axis=0)
    )

    user_profile = csr_matrix(
        np.asarray(user_profile)
    )

    # Eligible candidate movies
    eligible = [
        movie_id
        for movie_id in candidates
        if movie_id not in rated_movie_ids
        and movie_id in movie_id_to_index
    ]

    if not eligible:
        return {}

    indices = [
        movie_id_to_index[movie_id]
        for movie_id in eligible
    ]

    candidate_vectors = tfidf_matrix[indices]

    # --------------------------------------------------
    # 3.1 Add time-safe tags when requested
    # --------------------------------------------------

    if include_tags and tag_weight > 0:

        # Strict temporal filtering:
        # Only tags BEFORE the last Train rating
        eligible_tags = tags[
            (tags["timestamp"] < last_train_rating)
            & tags["movieId"].isin(movie_id_to_index)
            & tags["tag"].notna()
            & tags["tag"].astype(str).str.contains(
                r"\w", regex=True, na=False
            )
        ].copy()

        if not eligible_tags.empty:

            # Group tags by movie
            tags_by_movie = (
                eligible_tags
                .groupby("movieId")["tag"]
                .agg(
                    lambda values: " ".join(
                        values.astype(str)
                    )
                )
            )

            tag_movie_ids = (
                tags_by_movie.index.astype(int).tolist()
            )

            # TF-IDF representation of tags
            tag_vectorizer = TfidfVectorizer(
                token_pattern=r"(?u)\b\w+\b"
            )

            tag_matrix = tag_vectorizer.fit_transform(
                tags_by_movie.tolist()
            )

            tag_id_to_index = {
                movie_id: index
                for index, movie_id in enumerate(tag_movie_ids)
            }

            # Tags of user's rated Train movies
            rated_tag_rows = [
                (position, tag_id_to_index[int(movie_id)])
                for position, movie_id in enumerate(
                    user_train["movieId"]
                )
                if int(movie_id) in tag_id_to_index
            ]

            if rated_tag_rows:

                rating_positions, tag_indices = zip(
                    *rated_tag_rows
                )

                tag_weights = profile_weights[
                    list(rating_positions)
                ]

                # Weighted tag profile
                tag_profile = (
                    tag_matrix[list(tag_indices)]
                    .multiply(
                        tag_weights[:, np.newaxis]
                    )
                    .sum(axis=0)
                )

                tag_profile = csr_matrix(
                    np.asarray(tag_profile)
                )

                # Candidate tag vectors
                candidate_tag_rows = [
                    tag_matrix[
                        tag_id_to_index[movie_id]
                    ]
                    if movie_id in tag_id_to_index
                    else csr_matrix(
                        (1, tag_matrix.shape[1])
                    )
                    for movie_id in eligible
                ]

                candidate_tags = vstack(
                    candidate_tag_rows,
                    format="csr"
                )

                # Combine genre and tag profiles
                user_profile = hstack(
                    [user_profile, tag_weight * tag_profile],
                    format="csr"
                )

                candidate_vectors = hstack(
                    [candidate_vectors, tag_weight * candidate_tags],
                    format="csr"
                )

    # --------------------------------------------------
    # 3.2 Calculate candidate similarities
    # --------------------------------------------------

    similarities = cosine_similarity(
        user_profile,
        candidate_vectors
    )[0]

    similarities = np.clip(
        similarities, 0.0, 1.0
    )

    return {
        movie_id: float(score)
        for movie_id, score in zip(
            eligible, similarities
        )
    }


# --------------------------------------------------
# 4. Public functions
# --------------------------------------------------

def get_scores(user_id, movie_ids) -> dict:
    """
    Content-Based scores used by the hybrid (genres only).

    Genres only is the version chosen on Validation in
    notebooks/03_content_based.ipynb: adding tags lowered
    NDCG@10 for every tag weight tested.
    """
    return _get_scores(user_id, movie_ids, include_tags=False)


def get_genres_only_scores(user_id, movie_ids) -> dict:
    """Genres only (same as get_scores), kept for the Validation comparison."""
    return _get_scores(user_id, movie_ids, include_tags=False)


def get_genres_tags_scores(user_id, movie_ids, tag_weight: float = 1.0) -> dict:
    """Genres + time-safe tags, tag block weighted by tag_weight (variant)."""
    return _get_scores(user_id, movie_ids, include_tags=True, tag_weight=tag_weight)
