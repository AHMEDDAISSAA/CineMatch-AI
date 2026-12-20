"""
CineMatch-AI — API FastAPI
Auteur : Ahmed Aissa

Lancement, depuis la racine du projet :
    uvicorn backend.main:app --reload
Documentation interactive : http://localhost:8000/docs

Les URL et les champs de base des réponses (movie_id, title, genres, score) n'ont pas changé depuis la
version à faux scores : le frontend n'a rien à modifier. Champs ajoutés : explanation, collab_score,
content_score, et les paramètres optionnels mood et diversity.
"""

import json
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from src.mood import MOODS
from src.recommender import DEFAULT_ALPHA, Recommender

ROOT = Path(__file__).resolve().parent.parent
METRICS_PATH = ROOT / "docs" / "results" / "validation_metrics.json"

engine: Recommender | None = None


@asynccontextmanager
async def lifespan(_app):
    # Chargé une seule fois au démarrage ; le SVD est relu depuis models/ (src/model_store.py)
    global engine
    engine = Recommender(verbose=True)
    yield


app = FastAPI(title="CineMatch AI", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def check_mood(mood):
    if mood is not None and mood not in MOODS:
        raise HTTPException(status_code=422, detail=f"Humeur inconnue. Choix possibles : {', '.join(MOODS)}")


@app.get("/health")
def health():
    return {"status": "ok", "models_loaded": engine is not None}


@app.get("/recommendations/{user_id}")
def recommendations(user_id: int,
                    alpha: float = Query(DEFAULT_ALPHA, ge=0.0, le=1.0, description="poids du collaboratif"),
                    top_n: int = Query(10, ge=1, le=50),
                    mood: str | None = Query(None, description="humeur, voir /moods"),
                    diversity: bool = Query(False, description="reclassement MMR pour varier les genres")):
    check_mood(mood)
    if not engine.is_known(user_id):
        raise HTTPException(status_code=404,
                            detail="Utilisateur inconnu. Pour un nouvel utilisateur : POST /recommendations/new-user")
    return engine.recommend(user_id, alpha=alpha, n=top_n, mood=mood, diversity=diversity)


@app.get("/movies/search")
def search(q: str = Query(..., min_length=1), limit: int = Query(20, ge=1, le=100)):
    return engine.search(q, limit)


@app.get("/movies/{movie_id}/similar")
def similar(movie_id: int, top_n: int = Query(10, ge=1, le=50)):
    try:
        return engine.similar(movie_id, top_n)
    except KeyError:
        raise HTTPException(status_code=404, detail="Film introuvable") from None


class NewUser(BaseModel):
    genres: list[str] = Field(..., min_length=1)
    top_n: int = Field(10, ge=1, le=50)
    mood: str | None = None


@app.post("/recommendations/new-user")
def new_user(body: NewUser):
    check_mood(body.mood)
    try:
        return engine.recommend_new_user(body.genres, n=body.top_n, mood=body.mood)
    except ValueError as err:
        raise HTTPException(status_code=422,
                            detail=f"Genres inconnus : {err.args[0]}. Voir /genres") from None


@app.get("/genres")
def genres():
    return engine.all_genres


@app.get("/moods")
def moods():
    return [{"id": k, "label": v["label"], "genres": v["genres"]} for k, v in MOODS.items()]


@app.get("/metrics")
def metrics():
    """Résultats sur Validation, exportés par notebooks/08_cold_start_diversity_ahmed.ipynb."""
    if not METRICS_PATH.exists():
        raise HTTPException(status_code=503, detail="Métriques non générées : exécuter le notebook 08")
    data = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    # Champ « models » conservé pour le frontend (rmse / mae, null si non applicable)
    data["models"] = (
        [{"name": r["name"], "rmse": r["rmse"], "mae": r["mae"]} for r in data["rating"]]
        + [{"name": r["name"], "rmse": None, "mae": None} for r in data["ranking"]]
    )
    return data
