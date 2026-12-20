"""
CineMatch-AI — Évaluation finale sur Test (UNE SEULE FOIS)
Auteur : Ahmed Aissa

À lancer seulement quand l'équipe a figé les modèles, alpha et les critères de succès
(docs/criteres_succes.md). Aucune décision ne doit être prise après avoir vu ces chiffres.

Protocole :
- les modèles sont réentraînés sur Train + Validation, avec les réglages choisis sur Validation
  (PureSVD k = 12, Content-Based genres seuls, popularité m = 50) ;
- candidats : films jamais notés par l'utilisateur dans Train ni Validation ;
- pertinent : note >= 4 dans Test ; métriques P@10, R@10, NDCG@10, couverture ;
- le résultat est écrit dans docs/results/test_metrics.json ; le script refuse de tourner une
  deuxième fois si ce fichier existe.

Vérification sans toucher au Test (même code, Train -> Validation) :
    python scripts/final_test_evaluation.py --check-on-validation
Évaluation finale :
    python scripts/final_test_evaluation.py --alpha 1.0 --i-confirm-models-are-frozen

Le volet A (supervisé) a sa propre cellule de Test dans notebooks/06_supervised.ipynb (RUN_TEST = True).
"""

import argparse
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src import content_based  # noqa: E402
from src import evaluation as ev  # noqa: E402
from src.cold_start import new_user_scores, weighted_popularity  # noqa: E402
from src.collaborative import RANKING_FACTORS, CollaborativeSVD  # noqa: E402
from src.hybrid import hybrid_scores, normalize, top_n  # noqa: E402
from src.split import temporal_split  # noqa: E402

K, LIKE = 10, 4.0
OUT = ROOT / "docs" / "results" / "test_metrics.json"


def evaluate(fit_part, eval_part, movies, alpha):
    """Entraîne sur fit_part, évalue le classement sur eval_part."""
    collab = CollaborativeSVD(n_factors=RANKING_FACTORS, residual=False).fit(fit_part)
    content_based.train = fit_part  # le Content-Based construit les profils sur ces notes
    popularity = weighted_popularity(fit_part)

    relevant = {u: set(g.loc[g["rating"] >= LIKE, "movieId"]) for u, g in eval_part.groupby("userId")}
    relevant = {u: s for u, s in relevant.items() if s}
    seen = fit_part.groupby("userId")["movieId"].apply(set).to_dict()
    all_movies = sorted(movies["movieId"].unique())
    genres = {m: ([] if g == "(no genres listed)" else g.split("|")) for m, g in zip(movies["movieId"], movies["genres"])}

    recs = {name: {} for name in ["Popularité", "Content-Based", "SVD", f"Hybride (alpha = {alpha})", "Nouvel utilisateur (genres)",
                                  "Nouvel utilisateur (popularité globale)"]}
    for u in relevant:
        cands = [m for m in all_movies if m not in seen.get(u, set())]
        c = normalize(dict(zip(cands, collab.scores(u, cands))))
        k = normalize(content_based.get_scores(u, cands))
        recs["Popularité"][u] = [m for m, _ in top_n({m: popularity.get(m, 0.0) for m in cands}, K)]
        recs["Content-Based"][u] = [m for m, _ in top_n(k, K)]
        recs["SVD"][u] = [m for m, _ in top_n(c, K)]
        recs[f"Hybride (alpha = {alpha})"][u] = [m for m, _ in top_n(hybrid_scores(c, k, alpha), K)]
        # Nouvel utilisateur simulé, comme dans 08_cold_start_diversity_ahmed.ipynb : ses 3 genres préférés
        # (films aimés, sinon tout l'historique) ; ses films déjà vus ne sont pas retirés des candidats.
        hist = fit_part[fit_part["userId"] == u]
        liked = hist[hist["rating"] >= LIKE]
        hist = liked if not liked.empty else hist
        fav = pd.Series([g for m in hist["movieId"] for g in genres.get(m, [])]).value_counts().index[:3].tolist()
        recs["Nouvel utilisateur (genres)"][u] = [m for m, _ in top_n(new_user_scores(fav, all_movies, popularity, "filter"), K)]
        recs["Nouvel utilisateur (popularité globale)"][u] = [m for m, _ in top_n(new_user_scores(fav, all_movies, popularity, "popularity"), K)]

    rows = []
    for name, r in recs.items():
        shown = {m for top in r.values() for m in top}
        rows.append({"model": name,
                     "precision_at_10": round(ev.mean_at_k(ev.precision_at_k, r, relevant, K), 4),
                     "recall_at_10": round(ev.mean_at_k(ev.recall_at_k, r, relevant, K), 4),
                     "ndcg_at_10": round(ev.mean_at_k(ev.ndcg_at_k, r, relevant, K), 4),
                     "coverage": round(len(shown) / len(all_movies), 4)})
    return {"evaluated_users": len(relevant), "results": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--alpha", type=float, default=1.0)
    parser.add_argument("--check-on-validation", action="store_true",
                        help="même calcul, Train -> Validation : vérifie le script sans regarder le Test")
    parser.add_argument("--i-confirm-models-are-frozen", action="store_true")
    args = parser.parse_args()

    ratings = pd.read_csv(ROOT / "data" / "raw" / "ratings.csv")
    movies = pd.read_csv(ROOT / "data" / "raw" / "movies.csv")
    train, val, test = temporal_split(ratings)

    if args.check_on_validation:
        res = evaluate(train, val, movies, args.alpha)
        print(pd.DataFrame(res["results"]).set_index("model").to_string())
        return
    if not args.i_confirm_models_are_frozen:
        sys.exit("Refusé : ajouter --i-confirm-models-are-frozen une fois alpha et les critères décidés en équipe.")
    if OUT.exists():
        sys.exit(f"Refusé : {OUT.relative_to(ROOT)} existe déjà. Le Test ne s'évalue qu'une fois.")

    res = evaluate(pd.concat([train, val]), test, movies, args.alpha)
    res.update(split="test", alpha=args.alpha, date=str(date.today()),
               protocol="modèles réentraînés sur Train + Validation, réglages choisis sur Validation")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(pd.DataFrame(res["results"]).set_index("model").to_string())
    print("Écrit :", OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
