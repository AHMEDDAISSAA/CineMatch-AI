# 2. Data Understanding

## 2.1 Source et périmètre des données

Le projet s'appuie sur le dataset **MovieLens Latest Small** (GroupLens), composé de quatre fichiers bruts : `movies.csv` (9 742 films), `ratings.csv` (100 836 notes), `tags.csv` (3 683 tags) et `links.csv` (9 742 liens externes). Les identifiants `userId` et `movieId` sont des entiers (`int64`) et servent de clés de jointure entre les tables. La période couverte par les notes s'étend sur **22,5 ans** (de 1996 à 2018), ce qui confère au jeu une profondeur temporelle suffisante pour un protocole de split chronologique par utilisateur.

![Notes par année](../figures/annees.png)

*Figure 2.1 — Répartition des notes par année. Le pic de 2000 (≈ 10 000 notes) et la reprise après 2015 (≈ 6 000 à 8 000 notes/an) structurent la chronologie du dataset.*

## 2.2 Dimensions et densité

La matrice utilisateur-film est extrêmement creuse : avec **610 utilisateurs**, **9 724 films notés** et **100 836 notes**, la densité observée est de **1,70 %** (100 836 / (610 × 9 724)). Autrement dit, **98,30 %** des couples (utilisateur, film) ne sont pas observés.

![Cible et densité](../figures/cible_densite.png)

*Figure 2.2 — À gauche : équilibre de la cible binaire « aime » (48,2 % de notes ≥ 4). À droite : densité de la matrice utilisateurs × films (1,70 % de couples notés, 98,30 % vides).*

Ce niveau de parcimonie est caractéristique des datasets de recommandation à grande échelle. Il impose des contraintes fortes : les modèles collaboratifs doivent gérer un très grand nombre de couples non observés, et les statistiques par film ou par utilisateur sont souvent bruitées sur les faibles volumes.

## 2.3 Distribution des notes et biais de positivité

La note moyenne est de **3,50** (écart-type 1,04), avec une médiane à 3,5 et un mode à **4,0** (26 818 notes, soit 26,6 %). La distribution est **asymétrique à droite** : **48,2 % des notes sont ≥ 4**, ce qui traduit un biais de positivité documenté sur MovieLens.

![Distribution des notes](../figures/notes.png)

*Figure 2.3 — Distribution des notes (part en %). Le pic à 4,0 et la proportion élevée de notes ≥ 4 confirment le biais de positivité.*

Ce biais a deux conséquences directes pour la modélisation :
- La cible binaire `target_like` (note ≥ 4) est **relativement équilibrée** (48,2 % de positifs), ce qui est favorable à la classification.
- Les métriques de régression (RMSE, MAE) doivent être interprétées avec prudence : l'écart-type des notes est de 1,04 sur l'ensemble du dataset, et un modèle qui prédit toujours la moyenne de Train obtient un RMSE de 1,06 sur Validation (`04_collaborative_svd.ipynb`). C'est la référence à battre.

## 2.4 Longue traîne et couverture des films

Le dataset présente une longue traîne marquée : 35,4 % des films ne reçoivent qu'une seule note (3 446 films sur 9 724, sur l'ensemble du dataset). Dans Train, cette proportion reste élevée (34,8 %, soit 2 867 films sur 8 246), ce qui confirme que le phénomène n'est pas un artefact du split. Le nombre médian de notes par film est de 3, tandis que le film le plus populaire cumule plusieurs centaines de notes.

![Top 10 genres](../figures/genres.png)

*Figure 2.4 — Top 10 des genres par nombre de films. Drama (≈ 4 400 films) et Comedy (≈ 3 800) dominent largement, suivis de Thriller, Action et Romance.*

![Top 10 films populaires](../figures/populaires.png)

*Figure 2.5 — Top 10 des films les plus populaires (score = moyenne pondérée sur Train). Les classiques (Shawshank Redemption, Godfather, Fight Club, Star Wars, Matrix…) dominent.*

Cette distribution a des implications directes sur le volet supervisé : les statistiques `film_mean` et `film_cnt` calculées sur Train sont peu fiables pour les films à faible compteur, ce qui justifie le recours à un **encodage leave-one-out** et à une **moyenne de repli** (moyenne globale de Train) lorsque le compteur est nul. Elle explique aussi pourquoi le filtrage collaboratif pur (SVD) souffre sur les films peu notés, et pourquoi le modèle hybride combine plusieurs sources de signal.

## 2.5 Activité des utilisateurs

L'activité des utilisateurs est **très hétérogène** : la médiane est de **70,5 notes par utilisateur** pour une moyenne de **165,3**, et la distribution s'étend de **20 notes** (minimum, garde-fou du split) à **2 698 notes** (maximum). L'écart entre moyenne et médiane traduit une forte asymétrie : la boîte à moustaches montre de nombreux utilisateurs très actifs au-delà de 500 notes, et quatre au-delà de 1 500 notes.

![Activité des utilisateurs](../figures/activite.png)

*Figure 2.6 — Distribution du nombre de notes par utilisateur. La moitié des utilisateurs a moins de 71 notes (49,5 % se situent entre 50 et 300 notes), avec une longue traîne d'utilisateurs très actifs.*

![Nombre de notes par utilisateur](../figures/outliers.png)

*Figure 2.7 — Boîte à moustaches du nombre de notes par utilisateur. Médiane = 70,5 ; quatre utilisateurs dépassent 1 500 notes.*

Cette hétérogénéité justifie le **split temporel par utilisateur** (plutôt qu'un split global) : chaque utilisateur contribue proportionnellement à Train, Validation et Test, ce qui évite qu'un petit nombre d'utilisateurs très actifs ne domine l'évaluation.

## 2.6 Qualité des données

Les contrôles d'intégrité menés dans le notebook 01 montrent que :
- **Aucune valeur manquante** dans `movies.csv`, `ratings.csv` et `tags.csv` ; seules **8 valeurs de `tmdbId`** sont absentes dans `links.csv` (converties en entier nullable).
- **Aucun doublon exact** dans aucun des quatre fichiers.
- **Aucune paire `(userId, movieId)` dupliquée** dans `ratings.csv`.
- **5 titres de films en double** (même titre, `movieId` différents) : *Confessions of a Dangerous Mind (2002)*, *Emma (1996)*, *Eros (2004)*, *Saturn 3 (1980)*, *War of the Worlds (2005)*. Ces doublons ne compromettent pas les jointures par `movieId`, mais ils peuvent créer une ambiguïté lors de la recherche par titre.

## 2.7 Corrélations entre variables des films

L'analyse des corrélations (Pearson) entre variables agrégées des films (`rating_count`, `mean_rating`, `year`, `n_genres`) montre uniquement des liens faibles :
- `rating_count` et `mean_rating` : **r = 0,13**, corrélation positive faible (les films populaires sont un peu mieux notés).
- `year` et `mean_rating` : **r = −0,11**, corrélation négative faible (les films récents sont légèrement moins bien notés).
- `rating_count` et `n_genres` : **r = 0,19**, corrélation positive faible (les films multi-genres sont un peu plus notés).

![Corrélations](../figures/correlations.png)

*Figure 2.8 — Matrice de corrélation entre variables des films. Toutes les corrélations restent faibles (|r| < 0,2), ce qui limite le risque de colinéarité dans les modèles supervisés.*

## 2.8 Démarrage à froid (cold start)

Le **démarrage à froid** concerne les films absents de Train mais présents dans Validation ou Test. Le graphique montre que **7,4 % des notes de Validation** et **9,5 % des notes de Test** portent sur des films jamais vus dans Train.

![Démarrage à froid](../figures/cold_start.png)

*Figure 2.9 — Part des notes portant sur des films absents de Train, en Validation (7,4 %) et en Test (9,5 %).*

Ce phénomène est structurel dans un split temporel : les films sortis après la période d'entraînement n'ont aucune note dans Train. Il justifie :
- Le recours à un **modèle content-based** (genres) pour les films sans historique.
- Une **stratégie de repli** dans le modèle hybride (score content-based seul, ou moyenne globale).
- Une **évaluation séparée** des performances sur les films froids vs. chauds.

## 2.9 Limites de granularité temporelle

L'horodatage MovieLens est à la **seconde**. Lorsque plusieurs notes d'un même utilisateur partagent le même timestamp, l'ordre réel de saisie est inconnu. Le split temporel utilise `movieId` comme critère de départage secondaire, et **167 utilisateurs** présentent au moins une égalité à une frontière Train/Validation ou Validation/Test (118 à la frontière Train/Validation, 117 à la frontière Validation/Test). Cette limite est documentée dans la section 3 (`03_data_preparation.md`) ; le tri est fait dans `src/split.py` (par `timestamp`, puis `movieId`). Elle est acceptée par convention : le contrôle chronologique porte sur `max(Train) ≤ min(Validation) ≤ min(Test)`, les égalités étant autorisées.

## 2.10 Synthèse pour la suite

| Indicateur | Valeur |
|---|---|
| Utilisateurs | 610 |
| Films (catalogue) | 9 742 |
| Films notés | 9 724 |
| Notes | 100 836 |
| Densité | 1,70 % |
| Note moyenne | 3,50 |
| Notes ≥ 4 | 48,2 % |
| Films avec 1 seule note (dataset complet) | 35,4 % (3 446 / 9 724) |
| Films avec 1 seule note (Train) | 34,8 % (2 867 / 8 246) |
| Période couverte | 22,5 ans (1996–2018) |
| Notes médianes / utilisateur | 70,5 (moyenne 165,3) |
| Notes médianes / film | 3 |
| Valeurs manquantes | 8 (`tmdbId`) |
| Doublons `(userId, movieId)` | 0 |
| Cold start Validation | 7,4 % |
| Cold start Test | 9,5 % |
| Utilisateurs avec égalités de timestamp | 167 |

Ces caractéristiques orientent la suite du projet : la **faible densité** et la **longue traîne** justifient une approche hybride (content-based + collaboratif + statistiques supervisées), tandis que le **biais de positivité**, le **cold start** et la **granularité temporelle** imposent des précautions dans l'évaluation et dans le choix des métriques.

![Split temporel](../figures/split.png)

*Figure 2.10 — Split temporel par utilisateur (80 / 10 / 10) : 80 896 notes en Train, 10 122 en Validation, 9 818 en Test.*