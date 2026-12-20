# Critères de succès et choix de alpha — proposition à valider en équipe

*Proposition d'Ahmed, 19/12/2026. À valider (ou modifier) par toute l'équipe **avant** de lancer
`scripts/final_test_evaluation.py`. Une fois le Test regardé, plus rien ne doit changer.*

## 1. Pourquoi décider maintenant
Si l'on choisit alpha ou un seuil après avoir vu les résultats de Test, le Test devient un deuxième jeu de
validation : le chiffre final serait optimiste et ne mesurerait plus la performance sur des données nouvelles.

## 2. Ce que disent les résultats de Validation (565 utilisateurs)

| Modèle | NDCG@10 | Couverture | Source |
|---|---:|---:|---|
| Popularité (baseline) | 0,0541 | 0,7 % | 05_hybrid_alpha_ahmed |
| SVD + content (alpha = 0,8) | 0,0786 | 4,4 % | 05_hybrid_alpha_ahmed |
| **SVD seul (alpha = 1)** | **0,0807** | 4,1 % | 05_hybrid_alpha_ahmed |

- Films absents de Train : **aucun** des 263 films froids aimés en Validation n'est retrouvé, quel que soit alpha.
  Dès alpha ≥ 0,6, l'hybride ne recommande plus aucun film froid (08_cold_start_diversity_ahmed).
- Le seul avantage mesuré de alpha = 0,8 est une couverture un peu plus grande (4,4 % contre 4,1 %), pour −2,6 % de NDCG@10.

## 3. Proposition

**alpha = 1 (SVD seul)** pour les utilisateurs connus. Raisons : meilleur NDCG@10 (règle fixée au départ),
et l'argument du cold start en faveur de alpha < 1 n'est pas confirmé par les mesures.
Le Content-Based reste utilisé pour : les films similaires, les explications, les nouveaux utilisateurs (genres).

Options de l'API, désactivées par défaut : `diversity=true` (MMR, λ = 0,8 : −1,9 % de NDCG, +10 % de
diversité intra-liste) et `mood`.

## 4. Critères de succès proposés (sur Test)

| Volet | Critère | Seuil proposé | Repère sur Validation |
|---|---|---|---|
| Recommandation | NDCG@10 du modèle retenu vs popularité | **au moins +20 %** | +49 % |
| Recommandation | Couverture du catalogue | **au moins 3 %** (popularité : 0,7 %) | 4,1 % |
| Nouvel utilisateur | NDCG@10 de la stratégie par genres | **au moins 0,8 × popularité globale** | 0,96 × |
| Volet A, classification | F1 du modèle retenu | **≥ 0,62**, et AUC **≥ 0,72** | F1 0,671, AUC 0,768 |
| Volet A, régression | RMSE | **inférieur de 10 % à la baseline** (moyenne de Train) | −15 % (0,898 contre 1,062) |

Les seuils sont volontairement **en dessous** des résultats de Validation : le Test contient des notes plus
récentes (plus de films absents de Train : 9,5 % contre 7,4 %), on s'attend donc à une baisse.

## 5. Décision de l'équipe

- [x] alpha retenu : **1 (SVD seul, PureSVD k = 12)** pour les utilisateurs connus ; nouvel utilisateur : stratégie `filter`.
- [x] critères ci-dessus acceptés sans modification. Référence du critère « nouvel utilisateur » : la stratégie
      `popularity` de `src/cold_start.py` (popularité globale, mêmes candidats), comme dans le notebook 08
      (0,0313 / 0,0325 = 0,96 sur Validation).
- [x] décision prise le 20/12/2026 par Ahmed Aissa (chef de projet), avant toute lecture du Test : ce commit
      de gel précède le fichier `docs/results/test_metrics.json`.

Ensuite seulement : `python scripts/final_test_evaluation.py --alpha 1.0 --i-confirm-models-are-frozen`
et, pour le volet A, `RUN_TEST = True` dans `notebooks/06_supervised.ipynb`.
