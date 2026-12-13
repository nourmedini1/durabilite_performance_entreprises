# Reproduire le jeu de données et son analyse

Ce dossier accompagne *Durabilité et performance des entreprises, 2021–2025*. Les scripts utilisent Python 3.10 ou plus récent et sa bibliothèque standard. Ils s’exécutent hors ligne.

## Construire les fichiers

Depuis le dossier `reproductibilite`, exécuter `python3 construire.py --sortie /tmp/reproduction-dataset`.

Le script assemble les observations, applique les relevés vérifiés, recalcule les indicateurs et contrôle les empreintes des fichiers. Les entrées versionnées dans `entrees/` contiennent les observations normalisées, les relevés d’émissions et de comptes, les composantes de production et le contexte pays–année. Le manifeste conserve les empreintes SHA-256 des entrées et des fichiers livrés.

La commande produit trois fichiers.

| Fichier | Contenu |
| --- | --- |
| `dataset.csv` | 99 observations pour 37 entités. La clé combine `company_id` et `year`. |
| `metadata.csv` | Dictionnaire des champs, sources, règles de calcul et limites. |
| `dataset.csv-metadata.json` | Schéma CSVW exploitable par un programme, avec les noms et types de colonnes ainsi que la clé. |

La lecture des rapports a été assistée par IA. Les relevés retenus ont été vérifiés dans les documents d’origine en contrôlant l’année, l’unité et le périmètre. Pour retrouver une source, filtrer `section=provenance` dans `metadata.csv` avec `company_id`, `year_start` et `key`. La page, le tableau ou la cellule figure dans `source_location`, et le lien dans `source_url` lorsqu’il est disponible.

## Analyser le jeu livré

Par défaut, le script utilise `dataset.csv` et `metadata.csv` dans le dossier parent. Pour analyser une reconstruction, indiquer les deux chemins.

```sh
python3 analyse.py --act entrees/comparaison_act_2023.csv \
  --sortie /tmp/resultats-dataset.json --tableau /tmp/statistiques_champs.csv
```

Le script calcule la couverture, les statistiques et les moyennes d’intensité. `--tableau` exporte les statistiques des 78 champs et `--act` reproduit le test ACT. Les notes CDP sont réservées à un usage autorisé et ne sont pas distribuées avec cette édition. Cette édition affiche donc les tests CDP comme indisponibles. Le rapport en présente les résultats agrégés de l’analyse initiale. Sans `--sortie`, le JSON s’affiche dans le terminal.

Dans le jeu de données, « amont » désigne uniquement la catégorie des activités de production de pétrole et de gaz. L’analyse CDP utilise l’intensité `scope1_2_intensity_kgco2e_per_boe`, calculée avec le Scope 1 et le Scope 2 par localisation. Une cellule vide peut signaler une donnée manquante ou un champ hors périmètre. Un zéro publié compte comme une valeur renseignée.

Les conditions de redistribution dépendent des sources. Les indications de réutilisation figurent dans la section `dataset` de `metadata.csv`. [Conditions de CDP](https://www.cdp.net/en/terms-and-conditions)

### Analyse CDP avec des notes locales

Avec l’autorisation requise par CDP, fournir un CSV UTF-8 séparé contenant `company_id`, `cdp_assessment_year` et `cdp_climate_score`. Ajouter une ligne par entreprise productrice de pétrole et de gaz observée en 2023 (19 lignes), avec l’année d’évaluation `2024`. Pour le test facultatif Tourmaline, ajouter sa note avec l’identifiant `tourmaline-oil` et l’option `--tourmaline`.

```sh
python3 analyse.py --notes-cdp /chemin/prive/notes-cdp-2024.csv --sortie /tmp/resultats-cdp.json
```

Le script conserve les notes locales hors des CSV livrés. Les résultats reflètent les valeurs fournies.
