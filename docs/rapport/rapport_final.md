# CineMatch AI — Rapport final

**Un système de recommandation de films, construit à quatre, de la donnée brute jusqu'à l'application.**

Ahmed Aissa · Asma Limayem · Eya Hmad · Aziz Jomaa<br>
Décembre 2026

---

## Avant-propos

Au départ, nous avions une idée simple, et sans doute un peu naïve : « faire un mini Netflix ». Il y avait
quatre fichiers CSV, 100 836 notes et l'envie de comprendre comment une plateforme arrive à proposer un film
qu'on a envie de voir.

Ce rapport raconte ce que nous avons construit, et aussi la façon dont nous l'avons construit. Nous nous sommes
trompés plusieurs fois. Nous avons parfois dû défaire un résultat qui nous plaisait parce qu'il reposait sur une
fuite de données. Nous avons appris, souvent à nos dépens, qu'un modèle « intelligent » ne bat pas forcément une
simple liste des films les plus populaires. Nous avons gardé ces étapes dans le rapport : c'est là que nous avons
le plus appris.

Tous les chiffres présentés ici sont relus dans les notebooks et dans les fichiers de résultats du dépôt
(`docs/results/`). Aucun n'a été arrondi pour paraître meilleur.

---

## 1. Business Understanding

### 1.1 Le problème

Un catalogue de près de 10 000 films est trop grand pour qu'un utilisateur le parcoure. Le rôle d'un
système de recommandation est de lui proposer, parmi les films qu'il n'a pas encore vus, une courte liste
(ici **10 films**) qui a de bonnes chances de lui plaire.

### 1.2 Nos objectifs

1. Construire et comparer trois approches : **Content-Based** (les genres des films), **filtrage
   collaboratif** (les goûts des utilisateurs qui se ressemblent) et un **hybride** des deux, réglé par un
   poids `α`.
2. Traiter les cas difficiles : le **nouvel utilisateur** sans historique (*cold start*), les films
   absents des données d'entraînement, le besoin de **variété** et d'**explication**.
3. Ajouter deux volets d'analyse : un volet **supervisé** (prédire si un utilisateur va aimer un film) et
   un volet **non supervisé** (repérer des profils d'utilisateurs).
4. Livrer quelque chose d'**utilisable** : une API et une interface où l'on peut tester les recommandations.

### 1.3 Critères de succès, fixés avant le Test

C'est une règle sur laquelle nous ne voulions pas tricher. Les seuils ci-dessous ont été écrits dans
`docs/criteres_succes.md` et **figés dans Git (commit `d85c9ec`) avant que le moindre chiffre de Test ne
soit calculé**. Ils sont volontairement plus bas que nos résultats de Validation, parce que le Test contient
les notes les plus récentes, donc plus de films inconnus.

| Volet | Critère | Seuil |
|---|---|---|
| Recommandation | NDCG@10 du modèle retenu par rapport à la popularité | au moins +20 % |
| Recommandation | Couverture du catalogue | au moins 3 % |
| Nouvel utilisateur | NDCG@10 de la stratégie par genres | au moins 0,8 × popularité globale |
| Volet A, classification | F1 et AUC | F1 ≥ 0,62 et AUC ≥ 0,72 |
| Volet A, régression | RMSE | 10 % sous la baseline (moyenne de Train) |

---

## 2. Data Understanding

Nous avons travaillé sur **MovieLens Latest Small** (GroupLens) : 610 utilisateurs, 9 742 films,
100 836 notes et 3 683 tags, sur 22,5 ans (1996-2018). L'analyse complète se trouve dans
`docs/rapport/section2.md` ; voici ce qui a réellement orienté nos choix.

**La matrice est presque vide.** Seuls **1,70 %** des couples (utilisateur, film) sont notés. Un
utilisateur moyen n'a vu qu'une infime partie du catalogue, ce qui rend la tâche difficile pour n'importe
quel modèle.

**Les gens notent ce qu'ils aiment.** La note moyenne est de 3,50 et **48,2 % des notes sont ≥ 4**. La
cible « aime » est donc presque équilibrée, ce qui est une bonne nouvelle pour la classification.

![Distribution des notes](../figures/notes.png)

*Figure 1 — Distribution des notes : un pic à 4,0 et un net biais de positivité.*

**La longue traîne.** 35,4 % des films n'ont qu'**une seule note**. Pour ces films, toute statistique
(« note moyenne du film ») est fragile. Cela a pesé sur la préparation des variables (section 3).

**L'activité est très inégale.** La médiane est de 70,5 notes par utilisateur, mais quatre utilisateurs
dépassent 1 500 notes. Si nous avions découpé les données globalement, quelques gros contributeurs
auraient dominé l'évaluation.

**Le démarrage à froid existe vraiment.** **7,4 %** des notes de Validation et **9,5 %** des notes de
Test portent sur des films jamais vus pendant l'entraînement. Aucun modèle collaboratif ne peut les
recommander, car il n'a jamais vu personne les noter.

![Démarrage à froid](../figures/cold_start.png)

*Figure 2 — Part des notes portant sur des films absents de Train.*

---

## 3. Data Preparation

Le détail est dans `docs/rapport/03_data_preparation.md`. Trois décisions ont structuré tout le reste du
projet.

### 3.1 Un découpage dans le temps, utilisateur par utilisateur

Pour chaque utilisateur, ses notes sont triées par date : les **80 % les plus anciennes** vont en Train,
les **10 % suivantes** en Validation, les **10 % les plus récentes** en Test. On apprend sur le passé et
on évalue sur le futur, comme dans la vraie vie. Le code est unique et partagé par toute l'équipe
(`src/split.py`), et il donne toujours **80 896 / 10 122 / 9 818** notes.

![Split temporel](../figures/split.png)

*Figure 3 — Le découpage temporel 80 / 10 / 10.*

### 3.2 La chasse aux fuites de données

C'est sans doute la leçon la plus importante du projet. Nous avons trouvé et corrigé plusieurs fuites,
parfois tard :

- Les **statistiques de notes** (moyenne d'un film, d'un utilisateur, popularité) sont calculées
  **uniquement sur Train**. Pour les lignes de Train elles-mêmes, Asma a utilisé un encodage
  **leave-one-out** : on retire la note de la ligne avant de calculer la moyenne, sinon le modèle « voit »
  la réponse.
- Le **clustering** du volet B avait d'abord été lancé sur une matrice construite avec *toutes* les notes,
  Validation et Test compris. Il a été relancé sur la matrice Train d'Asma. Eya a ensuite corrigé la
  version de secours du code pour qu'elle n'utilise elle aussi que Train, avec un test automatique à la clé
  (`tests/test_unsupervised.py`).
- Les **tags** sont datés : un tag posé en 2018 décrit un film que l'utilisateur ne « connaissait » pas
  encore en 2010. Nous l'avons signalé et mesuré (section 4.1).
- Enfin, **le Test n'a été ouvert qu'une seule fois**, le 20/12/2026, après le gel des choix.

---

## 4. Modeling

### 4.1 Content-Based (Eya)

Chaque film est décrit par ses genres, transformés en jetons (`Sci-Fi` → `scifi`) puis pondérés par
**TF-IDF**. Le profil d'un utilisateur est la moyenne des films qu'il a aimés dans Train, et le score
d'un film est sa **similarité cosinus** avec ce profil. Les matrices restent creuses : une matrice de
similarité complète aurait pesé environ 750 Mo.

Une surprise : **ajouter les tags fait baisser le NDCG** (0,0033 contre 0,0052 avec les genres seuls),
quel que soit leur poids. Nous avons donc gardé les genres seuls. C'était un peu frustrant, mais c'est la
Validation qui décide, pas notre intuition.

### 4.2 Filtrage collaboratif (Aziz)

Aziz a construit `src/collaborative.py` en deux étages :

- pour **prédire une note** : moyenne globale + biais utilisateur + biais film, puis un **SVD des
  résidus** (k = 20). Le RMSE de Validation passe de **1,062** (moyenne seule) à **0,894** (biais), puis à
  **0,888** ;
- pour **classer des films** : **PureSVD** (k = 12) sur la matrice creuse utilisateurs-films de Train.

### 4.3 L'hybride et le réglage de α (Ahmed)

`score = α × score_collaboratif + (1 − α) × score_content`, avec des scores ramenés entre 0 et 1.

Notre première version de l'hybride utilisait… la popularité comme « collaboratif », faute de vrai
modèle. Le gain paraissait correct (+7,5 % de NDCG), mais la comparaison n'était pas celle que nous
voulions faire. Une cellule de contrôle écrasait aussi les résultats, si bien que le notebook affichait le
mauvais α. Une fois le SVD d'Aziz branché et ce bug corrigé, le réglage sur Validation a donné une réponse
claire, et un peu vexante pour l'hybride :

![Réglage de alpha](../figures/alpha.png)

*Figure 4 — NDCG@10 de Validation en fonction de α.*

**Le meilleur α est 1, c'est-à-dire le SVD seul** (NDCG@10 = 0,0807 contre 0,0786 à α = 0,8). Nous l'avons
accepté. Le Content-Based reste utile ailleurs : pour les films similaires, les explications et les
nouveaux utilisateurs.

### 4.4 Cold start, humeur, diversité, explications

- **Nouvel utilisateur** : il choisit quelques genres, et nous lui proposons les films les mieux notés
  (moyenne pondérée sur Train) parmi ces genres.
- **Humeur** : cinq humeurs (« joyeux », « frissons », « aventure », « émotion », « réflexion ») associées
  à des genres. C'est un choix de conception et non un modèle appris : MovieLens ne contient aucune donnée
  d'humeur, nous ne pouvons donc pas l'évaluer.
- **Diversité** : un reclassement **MMR** (λ = 0,8) fait passer la diversité intra-liste de 0,718 à 0,793
  pour une perte de NDCG d'environ 2 %. Il est proposé en option.
- **Explications** : chaque recommandation indique un film aimé qui en est proche et les genres qu'ils
  partagent (« Parce que vous avez aimé *Taxi Driver* »).

### 4.5 Volet A — supervisé (Asma pour les variables, Aziz pour les modèles)

À partir de 25 variables (année, 19 genres, moyennes et nombres de notes du film et de l'utilisateur),
deux tâches :

| Classification « aime » (note ≥ 4) | F1 Train | F1 Validation | AUC Validation |
|---|---:|---:|---:|
| Baseline (classe majoritaire) | — | 0,000 | 0,500 |
| KNN (k = 51) | **1,000** | 0,662 | 0,756 |
| SVM linéaire | 0,708 | 0,672 | 0,768 |
| **Régression logistique** (retenue) | 0,708 | 0,671 | 0,768 |

Le KNN est un bon exemple de sur-apprentissage : il obtient un F1 parfait sur Train et chute en Validation.
La régression logistique et le SVM linéaire sont à égalité à quelques millièmes près. Nous avons retenu la
régression logistique, qui donne directement une probabilité et reste facile à interpréter.

| Régression de la note | RMSE Validation | R² |
|---|---:|---:|
| Baseline (moyenne de Train) | 1,062 | 0,00 |
| Arbre de décision | 0,902 | 0,28 |
| Ridge | 0,898 | 0,28 |
| **Régression linéaire** (retenue) | 0,898 | 0,28 |

L'écart entre Train et Validation reste faible pour les modèles retenus (0,037 en F1, 0,025 en RMSE) : pas
de signe de fuite.

### 4.6 Volet B — non supervisé (Eya)

Sur la matrice des préférences par genre (Train uniquement), Eya a comparé K-Means, la CAH et DBSCAN.
K-Means trouve 2 groupes (silhouette 0,118), la CAH fait un peu moins bien (0,099) et DBSCAN ne trouve qu'un
seul groupe plus 5,6 % de bruit. L'ACP en 2 dimensions n'explique que 39,2 % de la variance.

Soyons honnêtes : **les segments sont peu séparés**. Ils restent descriptifs et ne servent pas à
recommander. C'est un résultat en soi : les goûts de genre de ces 610 personnes varient de façon continue
plutôt qu'en « tribus » bien distinctes.

---

## 5. Evaluation

### 5.1 Le protocole

- **Candidats** : tous les films que l'utilisateur n'a pas notés pendant l'apprentissage.
- **Pertinent** : un film noté ≥ 4 dans la période évaluée.
- **Métriques** : Precision@10, Recall@10, NDCG@10 (classement) et couverture du catalogue ; RMSE et MAE
  pour les notes. Le code est commun à toute l'équipe et testé (`src/evaluation.py`).
- **Pour le Test**, les modèles sont réentraînés sur Train + Validation avec les réglages choisis sur
  Validation, puis évalués une seule fois sur les 10 % de notes les plus récentes
  (`scripts/final_test_evaluation.py`, qui refuse de tourner une deuxième fois).

Juste avant le Test, en relisant ce script, nous avons trouvé un dernier problème : il ne calculait pas la
référence du critère « nouvel utilisateur ». Le critère n'aurait donc pas pu être vérifié. Le script a été
corrigé, puis contrôlé sur Validation, où il reproduit exactement les chiffres du notebook 08, **avant**
d'ouvrir le Test.

### 5.2 Résultats sur Test (559 utilisateurs)

| Modèle | P@10 | R@10 | NDCG@10 | Couverture |
|---|---:|---:|---:|---:|
| Content-Based (genres) | 0,0016 | 0,0029 | 0,0028 | 6,7 % |
| Popularité (baseline) | 0,0299 | 0,0516 | 0,0482 | 0,8 % |
| **SVD (α = 1), modèle retenu** | **0,0462** | **0,0962** | **0,0816** | **4,4 %** |
| Nouvel utilisateur (genres) | 0,0138 | 0,0336 | 0,0240 | 0,4 % |
| Nouvel utilisateur (popularité globale) | 0,0148 | 0,0374 | 0,0272 | 0,1 % |

![Validation et Test](../figures/test_vs_validation.png)

*Figure 5 — NDCG@10 sur Validation et sur Test.*

Ce qui nous a le plus rassurés, c'est que **le SVD tient sur Test** (0,0816 contre 0,0807 en Validation),
alors que la popularité recule (0,0482 contre 0,0541). Le modèle a appris quelque chose de plus durable
qu'une simple liste de succès.

Volet A sur Test : la régression logistique obtient **F1 = 0,662** et **AUC = 0,753** ; la régression
linéaire obtient **RMSE = 0,914** (MAE 0,710, R² 0,275), contre 1,076 pour la baseline.

### 5.3 Les critères de succès

| Critère | Seuil | Résultat sur Test | |
|---|---|---|---|
| NDCG@10 du SVD par rapport à la popularité | ≥ +20 % | **+69 %** (0,0816 / 0,0482) | atteint |
| Couverture du catalogue | ≥ 3 % | **4,4 %** | atteint |
| Nouvel utilisateur / popularité globale | ≥ 0,8 | **0,88** (0,0240 / 0,0272) | atteint |
| Classification : F1 et AUC | ≥ 0,62 et ≥ 0,72 | **0,662** et **0,753** | atteint |
| Régression : RMSE par rapport à la baseline | ≤ −10 % | **−15 %** (0,914 contre 1,076) | atteint |

**Les cinq critères sont atteints.** Comme prévu, tous les chiffres sauf celui du SVD baissent un peu entre
Validation et Test. C'est pour cette raison que nous avions fixé des seuils prudents.

### 5.4 Ce qui ne marche pas, et qu'il faut dire

- **Les chiffres absolus sont modestes.** Un NDCG@10 de 0,08 signifie qu'en moyenne, moins d'un film du
  top 10 fait partie de ceux que l'utilisateur notera ensuite ≥ 4. Sur un catalogue de 10 000 films où
  chacun n'en voit que quelques dizaines, c'est pourtant plus de 100 fois mieux qu'un tirage au
  hasard (NDCG 0,0007 en Validation).
- **Les films nouveaux restent invisibles.** Sur Validation, aucun des films « froids » aimés par les
  utilisateurs n'est retrouvé, quel que soit α. Le Content-Based seul ne suffit pas à les faire remonter.
- **Pour un nouvel utilisateur, choisir ses genres n'aide pas encore** : la popularité globale fait
  légèrement mieux (0,0272 contre 0,0240). L'intérêt du choix des genres est surtout la variété : la
  couverture passe de 0,1 % à 0,4 %.
- **Le Content-Based seul est faible** (NDCG 0,0028 sur Test) : les genres décrivent mal un goût.
- **L'humeur n'est pas évaluée**, faute de données.

---

## 6. Deployment

### 6.1 L'API

`backend/main.py` (FastAPI) sert les **vrais modèles**, entraînés sur Train. Le SVD est sauvegardé dans
`models/` avec une empreinte des données : l'API le recharge au démarrage au lieu de le réentraîner, et le
réentraîne automatiquement si les données changent.

| Endpoint | Rôle |
|---|---|
| `GET /recommendations/{user_id}` | top N, avec `alpha`, `mood`, `diversity` et une explication par film |
| `POST /recommendations/new-user` | recommandations à partir de genres choisis (cold start) |
| `GET /movies/search`, `GET /movies/{id}/similar` | recherche et films similaires |
| `GET /genres`, `GET /moods`, `GET /metrics` | listes et résultats des modèles |

### 6.2 L'application

L'interface React présente le projet et contient une **application branchée sur l'API** : choix d'un
utilisateur, curseur α, humeur, diversité, explications, nouvel utilisateur et films similaires. Le tableau
des résultats est lu directement depuis `/metrics`.

![Application : recommandations](../figures/app_recommandations.png)

*Figure 6 — Recommandations pour l'utilisateur 414, chacune avec son explication.*

![Application : nouvel utilisateur](../figures/app_nouvel_utilisateur.png)

*Figure 7 — Un nouvel utilisateur choisit Animation, Comedy et Sci-Fi.*

Une vidéo de démonstration d'environ 1 min 30 montre le parcours complet, de la page d'accueil à l'API.

### 6.3 Qualité

33 tests automatiques (`python -m pytest tests -q`) couvrent les métriques, le Content-Based, le
collaboratif, l'API et l'absence de fuite dans le volet B. Les réglages et seuils sont documentés dans `docs/`.

---

## 7. Ce que nous avons appris

**Fixer les règles communes très tôt.** Un seul split, une seule interface `get_scores`, un seul fichier de
métriques. Chaque fois que nous nous en sommes écartés, nous l'avons payé en temps de correction. Le jour
où les quatre parties se sont branchées dans la même API sans adaptation a été notre meilleure récompense.

**La préparation des données ne se termine jamais vraiment.** Le leave-one-out, la date des tags, la
matrice Train-only : chaque détail de préparation est revenu nous voir trois notebooks plus loin.

**Se méfier de ses intuitions.** Nous étions convaincus que les tags aideraient le Content-Based, et que
l'hybride battrait le SVD seul. Les deux fois, la Validation nous a donné tort, et nous l'avons suivie.

**Le sur-apprentissage se voit quand on le cherche.** Un KNN à 1,0 sur Train qui retombe à 0,66 en
Validation : comparer systématiquement Train et Validation est devenu un réflexe.

**Un résultat négatif bien mesuré reste un résultat.** Des segments d'utilisateurs peu séparés, des films
nouveaux jamais retrouvés : les dire clairement nous a semblé plus utile qu'un rapport où tout fonctionne.

*Chaque membre peut compléter cette section par un paragraphe personnel avant la remise.*

## 8. Perspectives

- Un modèle conçu pour les notes implicites (ALS, BPR) et un réglage plus fin du SVD.
- Faire remonter les films nouveaux : signal de contenu plus riche (synopsis, réalisateurs via `links.csv`),
  ou petit bonus de nouveauté.
- Une vraie mesure de l'humeur, par exemple avec un court questionnaire utilisateur.
- Un déploiement en ligne et un suivi des métriques dans le temps.

## 9. Répartition du travail

| Membre | Contributions principales |
|---|---|
| **Ahmed Aissa** | Chef de projet, conventions, split de référence, hybride et réglage de α, cold start, humeur, diversité, explications, API, sauvegarde des modèles, évaluation finale |
| **Asma Limayem** | EDA, nettoyage, exports, split et contrôles, variables supervisées (leave-one-out), matrice utilisateurs-genres, section Data Understanding |
| **Eya Hmad** | Content-Based (TF-IDF), étude des tags, volet B (K-Means, CAH, DBSCAN, ACP), correction de fuite dans le volet B |
| **Aziz Jomaa** | Filtrage collaboratif (biais, SVD, PureSVD), métriques d'évaluation, volet A supervisé, interface React |

## Annexes

- **Déclaration d'usage de l'IA** : `docs/ia_declaration.md`. Claude (Anthropic) a servi d'assistant pour
  l'organisation, les explications, des exemples de code et la mise en forme de ce rapport. Le code a été
  relu et exécuté, et chaque membre peut justifier ses choix en soutenance.
- **Résultats bruts** : `docs/results/validation_metrics.json`, `docs/results/test_metrics.json`,
  `docs/results/test_metrics_supervised.json`.
- **Données** : MovieLens Latest Small, F. Maxwell Harper et Joseph A. Konstan, *The MovieLens Datasets:
  History and Context*, ACM TiiS, 2015.

*Merci à GroupLens pour les données, et à chacun d'entre nous pour la patience dans les revues de code.*
