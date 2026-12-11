# 03 — Préparation des données et Feature Engineering

## 1. Source et dimensions

Le projet utilise **MovieLens Latest Small**. Les fichiers bruts sont conservés dans `data/raw/` et les versions préparées sont enregistrées dans `data/processed/`.

| Jeu préparé | Dimensions | Utilisation |
|---|---:|---|
| `movies_clean.csv` | 9 742 × 24 | Métadonnées des films, année et genres encodés |
| `ratings_clean.csv` | 100 836 × 7 | Notes, horodatage et variables calendaires |
| `tags_clean.csv` | 3 683 × 8 | Tags normalisés et variables calendaires |
| `links_clean.csv` | 9 742 × 3 | Identifiants externes des films |

Les identifiants `userId` et `movieId` sont conservés comme identifiants entiers. Les contrôles d'intégrité vérifient les doublons selon les clés métier et la présence des `movieId` référencés par les notes, tags et liens dans le catalogue des films.

## 2. Opérations de préparation et justification

### Films

- Extraction de l'année de sortie à partir du titre, puis création de `title_without_year` pour séparer le titre de son année.
- Encodage multi-hot des genres : une colonne binaire par genre. La catégorie `(no genres listed)` n'est pas considérée comme un genre et donne un vecteur de genres nul.
- Les 13 films dont l'année ne peut pas être extraite restent identifiables par `year_missing` dans le jeu supervisé. Pour fournir une variable numérique sans valeur manquante, `year` est imputée par la médiane des années connues (1999).

### Notes

- Conversion du timestamp Unix en date/heure dans le notebook de préparation, puis extraction de `rating_year`, `rating_month` et `rating_dayofweek` pour l'analyse temporelle.
- Vérification des valeurs manquantes et des doublons sur la clé `(userId, movieId)`.
- Conservation de `timestamp` dans `ratings_cf.csv`, `train.csv`, `validation.csv` et `test.csv`, afin de rendre le protocole temporel vérifiable et reproductible.

### Tags et liens externes

- Normalisation des tags : minuscules, suppression des espaces de début/fin et réduction des espaces successifs. Cela regroupe les variantes textuelles équivalentes.
- Conversion de `tmdbId` en entier nullable afin de conserver les valeurs manquantes sans transformer la colonne en texte.

## 3. Protocole de séparation temporelle

Le split est réalisé séparément pour chaque utilisateur, en triant les notes par `userId`, `timestamp`, puis `movieId`. Les proportions sont 80 % des notes les plus anciennes pour Train, 10 % suivantes pour Validation et 10 % les plus récentes pour Test. Le code commun est `src/split.py` (`temporal_split`). Les utilisateurs ayant moins de trois notes sont conservés intégralement dans Train par garde-fou ; le dataset Latest Small utilisé ici ne contient toutefois aucun utilisateur sous ce seuil (minimum observé : 20 notes).

| Ensemble | Nombre de notes | Part approximative |
|---|---:|---:|
| Train | 80 896 | 80,23 % |
| Validation | 10 122 | 10,04 % |
| Test | 9 818 | 9,74 % |
| **Total** | **100 836** | **100 %** |

Les dimensions correspondent au notebook de référence `00_reference_split_ahmed.ipynb`.

### Contrôles d'intégrité et limite des timestamps

- Aucun couple `(userId, movieId)` n'est commun à deux ensembles : les trois intersections sont nulles.
- Aucun utilisateur ne présente de dépassement chronologique entre Train et Validation, ni entre Validation et Test.
- Les égalités de timestamp sont autorisées : plusieurs notes peuvent avoir été enregistrées pendant la même seconde. Lorsque deux notes d'un même utilisateur ont le même timestamp, `movieId` sert de critère secondaire de tri. Avec le contrôle inclus dans le notebook, 167 utilisateurs présentent une égalité à au moins une frontière (118 à la frontière Train/Validation et 117 à la frontière Validation/Test ; certains utilisateurs sont concernés aux deux frontières).

La condition de contrôle est donc `max(Train) <= min(Validation) <= min(Test)` au niveau des frontières, et non une inégalité stricte. Cette convention évite de déplacer artificiellement les notes et de modifier les dimensions de référence. Elle constitue une limite de granularité : l'horodatage MovieLens est à la seconde et ne permet pas de connaître l'ordre réel de notes ayant le même timestamp.

## 4. Variables retenues pour l'apprentissage supervisé

Le fichier `data/processed/features_supervised.csv` contient une ligne par note (100 836 lignes, 31 colonnes) :

- Identifiants et contexte : `userId`, `movieId`, `timestamp`, `split`.
- Variable observée : `rating`.
- Cible binaire : `target_like` vaut 1 si `rating >= 4`, sinon 0.
- Variables du film : `year`, `year_missing` et 19 indicateurs multi-hot de genres.
- Statistiques de popularité et de comportement : `film_mean`, `film_cnt`, `user_mean`, `user_cnt`.

Les années manquantes sont imputées à 1999, médiane des années connues, et `year_missing` conserve le signal de l'imputation. Les variables numériques utilisées ne contiennent aucune valeur manquante après préparation.

Le fichier `data/processed/user_genre_matrix.csv` contient une ligne par utilisateur et 19 colonnes de genres, soit 610 × 20 avec `userId`. Pour chaque film noté dans Train, une unité est répartie équitablement entre ses genres ; les contributions sont ensuite divisées par le nombre de films distincts notés par l'utilisateur dans Train. Les valeurs représentent donc des proportions de préférences par genre. Validation et Test ne contribuent jamais à cette matrice.

## 5. Prévention de la fuite de données (Data Leakage)

Le Test n'est utilisé ni pour entraîner un modèle ni pour choisir ses paramètres. Les statistiques de notes sont calculées exclusivement sur Train.

Pour les lignes de Train, l'encodage des moyennes utilise un **leave-one-out complet** : pour le film et pour l'utilisateur, la note de la ligne est retirée de la somme et le compteur est décrémenté de 1. Ainsi, `film_cnt = nombre de notes du film dans Train - 1` et `film_mean = (somme des notes du film dans Train - rating de la ligne) / film_cnt`. Le même calcul est appliqué à `user_cnt` et `user_mean`. Si le compteur restant est nul (film ou utilisateur avec une seule note dans Train), la moyenne globale de Train est utilisée comme moyenne de repli, tandis que le compteur reste à zéro. Dans ce jeu, 2 867 films n'ont qu'une note dans Train ; leurs lignes Train sont contrôlées et utilisent bien cette règle.

Pour Validation et Test, les moyennes et compteurs sont calculés à partir de Train sans retrait de note. Si un film ou un utilisateur est absent de Train, son compteur vaut zéro et sa moyenne est remplacée par la moyenne globale de Train. Aucune note de Validation ou de Test n'entre dans ces calculs. Le notebook vérifie également que les statistiques recalculées pour Validation à partir de Train reproduisent exactement les valeurs exportées.

### Limite connue du leave-one-out et contrôle à effectuer

Le leave-one-out réduit la fuite directe de la cible, mais il peut encore créer une relation exploitable sur Train : pour un film donné, la moyenne calculée sans la ligne varie mécaniquement avec la note retirée. Un modèle à arbres peut combiner `film_cnt` et `film_mean` pour retrouver indirectement une partie de la note. Les scores Train peuvent alors être artificiellement élevés par rapport à Validation.

Pour chaque modèle, Aziz doit comparer les performances Train et Validation (AUC pour la classification ou RMSE pour la prédiction de note). Un écart important doit déclencher une investigation de cette fuite indirecte et de l'overfitting. Si le problème est confirmé, une solution est un encodage out-of-fold des statistiques de Train (par exemple 5 plis) : les statistiques d'une ligne sont calculées sur les quatre autres plis. Cette complexité supplémentaire n'est à introduire que si le contrôle révèle effectivement un écart préoccupant. L'effet attendu est plus faible pour Logistic Regression, KNN et SVM que pour les modèles à arbres.

## 6. Démonstration collaborative dans le Notebook 02

Les cellules de matrice utilisateur-film, de similarité et de recommandation du Notebook 02 restent une démonstration exploratoire construite sur les 100 836 notes. Elles ne constituent pas une évaluation du modèle. Toute évaluation collaborative devra reconstruire les matrices et similarités à partir de Train uniquement.
