def temporal_split(ratings, train_frac=0.8, val_frac=0.1):
    """Split ratings chronologically per user; users with <3 ratings stay in Train."""
    r = ratings.sort_values(["userId", "timestamp", "movieId"], kind="mergesort")
    n = r.groupby("userId")["movieId"].transform("size")
    position = r.groupby("userId").cumcount()
    frac = position / n

    # Guardrail required by the project convention. On MovieLens Latest Small,
    # every user has at least 20 ratings, so this does not change current dimensions.
    small_user = n < 3

    train = r[small_user | (frac < train_frac)].copy()
    val = r[(~small_user) & (frac >= train_frac) & (frac < train_frac + val_frac)].copy()
    test = r[(~small_user) & (frac >= train_frac + val_frac)].copy()
    return train, val, test
