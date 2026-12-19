"""
CineMatch-AI
Sauvegarde et rechargement des modèles entraînés
Auteur : Ahmed Aissa

L'API ne doit pas réentraîner le SVD à chaque démarrage. Le modèle de classement (PureSVD) et la
popularité sont donc sauvegardés dans models/ (non versionné) avec une empreinte des données et des
réglages. Au démarrage :
- si le fichier existe et que l'empreinte correspond -> on le recharge ;
- sinon (données ou réglages changés, premier lancement) -> on réentraîne sur Train et on sauvegarde.
"""

import hashlib
from pathlib import Path

import joblib
import pandas as pd

from src import collaborative
from src.collaborative import RANKING_FACTORS, RATINGS_PATH, CollaborativeSVD
from src.split import temporal_split

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MODELS_DIR = PROJECT_ROOT / "models"
MODEL_PATH = MODELS_DIR / "ranking_model.joblib"
FORMAT_VERSION = 1


def fingerprint(ratings_path=RATINGS_PATH):
    """Empreinte des données et des réglages : si l'une change, le modèle sauvegardé est périmé."""
    digest = hashlib.sha256(Path(ratings_path).read_bytes()).hexdigest()
    return {"ratings_sha256": digest, "ranking_factors": RANKING_FACTORS, "format": FORMAT_VERSION}


def train_ranking_model(ratings_path=RATINGS_PATH):
    """Entraîne PureSVD sur Train (même réglage que dans 04_collaborative_svd.ipynb)."""
    train, _validation, _test = temporal_split(pd.read_csv(ratings_path))
    return CollaborativeSVD(n_factors=RANKING_FACTORS, residual=False).fit(train)


def load_or_train(path=MODEL_PATH, ratings_path=RATINGS_PATH, verbose=True):
    """Recharge le modèle sauvegardé s'il est à jour, sinon l'entraîne et le sauvegarde.

    Le modèle est aussi installé dans src/collaborative.py : collaborative.get_scores l'utilise
    ensuite directement, sans réentraîner.
    """
    path = Path(path)
    expected = fingerprint(ratings_path)
    model = None
    if path.exists():
        saved = joblib.load(path)
        if saved.get("fingerprint") == expected:
            model = saved["model"]
            if verbose:
                print(f"Modèle rechargé depuis {path.name}")
    if model is None:
        model = train_ranking_model(ratings_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump({"fingerprint": expected, "model": model}, path)
        if verbose:
            print(f"Modèle entraîné sur Train et sauvegardé dans {path}")
    collaborative.set_ranking_model(model)
    return model
