# Durabilité et performance des entreprises

**Jeu de données 2021–2025 · Projet d’ingénierie des données · Année universitaire 2026–2027**

## Introduction

Nous avons rassemblé les comptes, les émissions et les notes de durabilité de 37 entreprises entre 2021 et 2025. Chez les producteurs de pétrole et de gaz, nous avons cherché à savoir si une meilleure note allait de pair avec moins d’émissions par unité produite.

## Contexte

Les comptes et les émissions viennent des rapports annuels, des bilans de durabilité et des publications réglementaires. Nous avons complété certains volumes de production avec les registres de l’ANH en Colombie et de l’ANP au Brésil. Pour les données de contexte, nous avons notamment utilisé la Banque mondiale pour le PIB et l’UCDP pour les conflits. Le pays retenu est celui du siège. Le lieu de production peut être différent. [ANH, production gazière 2023](https://anh.gov.co/documents/23472/Producci%C3%B3n_Fiscalizada_Gas_2023.xlsx) · [ANP, données de production](https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/fase-de-desenvolvimento-e-producao) · [Banque mondiale, PIB réel](https://data.worldbank.org/indicator/NY.GDP.MKTP.KD.ZG) · [UCDP, conflits](https://ucdp.uu.se/downloads/)

Une entreprise peut publier les comptes de tout le groupe et limiter son inventaire aux sites qu’elle exploite. Nous avons donc vérifié la période et le périmètre avant de rapporter les émissions à la production ou aux ventes.

## Structure

`dataset.csv` compte 99 lignes et 78 colonnes. Une ligne correspond à une entreprise et à une année. La clé est formée de `company_id` et `year`. Les métadonnées expliquent les champs, les unités, les calculs et les sources. Le schéma CSVW décrit les types et la clé pour l’import du tableau. [Données](dataset.csv) · [Métadonnées](metadata.csv) · [Schéma CSVW](dataset.csv-metadata.json) · [Recommandation du W3C](https://www.w3.org/TR/tabular-metadata/)

Avec 99 lignes, le CSV se lit aussi bien dans un tableur que dans un éditeur de texte. On peut le traiter en Python sans bibliothèque supplémentaire et voir les lignes modifiées dans Git. Un classeur Excel ajouterait surtout de la mise en page et des formules. JSON convient au schéma et Parquet présente surtout un intérêt pour de gros volumes. Les types et le sens des cellules vides sont précisés dans les métadonnées.

Les comptes sont conservés dans leur devise d’origine et convertis en USD courants. La marge nette rapporte le résultat net aux ventes. Le rendement des actifs (ROA) utilise la moyenne des actifs d’ouverture et de clôture.

Le Scope 1 couvre les émissions directes. Le Scope 2 de localisation repose sur le mix du réseau local. Le Scope 2 de marché tient compte des achats contractuels. Le Scope 3 couvre les autres émissions indirectes et ses catégories varient selon le rapport. [GHG Protocol, Scope 2 Guidance](https://ghgprotocol.org/scope-2-guidance) · [Norme Scope 3](https://ghgprotocol.org/corporate-value-chain-scope-3-standard)

L’intensité de production s’exprime en kg de CO₂e par baril équivalent pétrole (boe). Nous la calculons sur des volumes et des émissions de même période et de périmètre comparable.

```text
Intensité (kg CO₂e/boe) = 1 000 × (Scope 1 + Scope 2 de localisation, en tonnes CO₂e)
                        ÷ production annuelle en boe
```

## Reproductibilité

### Scripts

`construire.py` reconstruit les deux CSV et le schéma CSVW à partir des entrées versionnées, dont il contrôle les empreintes SHA-256. `preparer.py` applique les conversions et recalcule les indicateurs. `analyse.py` reproduit les statistiques, les moyennes d’intensité et l’essai ACT. Nous avons reproduit les deux CSV et le schéma à l’identique, octet pour octet. [Guide de reproductibilité](reproductibilite/README.md)

Depuis le répertoire `reproductibilite`, exécuter les commandes suivantes.

```bash
python3 construire.py --sortie reproduction
python3 analyse.py reproduction/dataset.csv reproduction/metadata.csv \
  --act entrees/comparaison_act_2023.csv --sortie reproduction/resultats.json \
  --tableau reproduction/statistiques_champs.csv
```

### Recherche dans les rapports

Nous avons repéré et marqué les pages contenant les comptes, les émissions ou les volumes recherchés. Nous avons utilisé l’IA pour faciliter la lecture des tableaux et relever les valeurs. Nous sommes ensuite revenus au document d’origine pour vérifier l’année, la colonne, l’unité et les sites couverts. Les scripts lisent les relevés vérifiés et peuvent être exécutés hors ligne.

Dans la section `provenance` des métadonnées, on retrouve une source à partir de l’identifiant de l’entreprise, de l’année et du champ. Les colonnes `source_location` et `source_url` indiquent où lire la valeur. [Métadonnées](metadata.csv)

| Entreprise | Valeur retenue | Source |
|---|---|---|
| PTTEP, 2021 | Ventes et transport par gazoduc, 6 824 007 milliers d’USD, soit 6 824 007 000 USD dans le CSV. | [États consolidés audités, compte de résultat, p. 15 (PDF p. 16)](https://links.sgx.com/FileOpen/YTD-21_PTTEP-Eng.ashx?App=Announcement&FileID=713837#page=16) |
| Ford, 2024 | Scope 2 de localisation, 2 174 000 t de CO₂e. La source donne la valeur en milliers de tonnes. | [Déclaration de durabilité 2026, PDF p. 53, comparatif 2024](https://www.ford.com/acslibs/content/dam/na/ford/en_us/documents/corporate/reports/2026-sustainability-statement.pdf#page=53) · [Scope 1, p. 52](https://www.ford.com/acslibs/content/dam/na/ford/en_us/documents/corporate/reports/2026-sustainability-statement.pdf#page=52) · [Scope 3, p. 54](https://www.ford.com/acslibs/content/dam/na/ford/en_us/documents/corporate/reports/2026-sustainability-statement.pdf#page=54) |
| Enauta, 2023 | Scope 1 de 75 750 t de CO₂e, Scope 2 de localisation de 11,9 t et production de 2 847 418,22 boe sur le champ Atlanta. | Onglet `Climate`, cellules `F69` et `F72`. La production est calculée à partir de 36 lignes du registre. [ESG Databook 2023](https://bravaenergia.com/wp-content/uploads/2024/05/Enauta-DatabookESG2023-EN.xlsx) · [Registre ANP en mer](https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/arquivos/arquivos-fase-de-desenvolvimento-e-producao/arquivos-producao-de-petroleo-e-gas-natural-nacional/pm/producao-mar-2023.csv) |
| Occidental, 2023 | Score global WBA de 19,4 et ACT de 11,4. | Classeur WBA 2023, onglet `2. Companies Overall Scores`, cellules `G58` et `I58`. [Tableau WBA 2023](https://www.worldbenchmarkingalliance.org/sites/default/files/2026-06/Datasheet_2023-Oil-and-Gas-Benchmark-17-July.xlsx) |

Les identifiants, le schéma et les références répondent à une partie des principes FAIR. L’accès à long terme demande un dépôt stable. Les colonnes CDP sont vides dans les CSV diffusés. La redistribution des notes individuelles demande l’accord de CDP Operations Limited. [Principes FAIR](https://doi.org/10.1038/sdata.2016.18) · [Conditions de réutilisation CDP](https://www.cdp.net/en/terms-and-conditions)

## Exploitabilité

### Couverture et statistiques

Les dates d’exercice sont renseignées sur 67 lignes, de janvier 2021 à décembre 2024. L’analyse initiale a rapproché les notes CDP 2024 de l’activité 2023.

| Année | 2021 | 2022 | 2023 | 2024 | 2025 |
|---|---:|---:|---:|---:|---:|
| Observations | 16 | 16 | 19 | 31 | 17 |
| Production renseignée | 16 | 16 | 19 | 16 | 0 |
| Scope 2 de localisation renseigné | 16 | 16 | 19 | 30 | 17 |
| Scope 3 renseigné | 6 | 11 | 15 | 25 | 17 |

Sur 7 722 cellules, 2 994 sont vides (38,77 %). Ce nombre comprend les champs hors périmètre. Les deux champs CDP sont également vides dans cette édition. La production est renseignée pour les 67 observations des producteurs de pétrole et de gaz suivis pour cette mesure.

Les statistiques ci-dessous donnent le même poids à chaque ligne renseignée. L’écart-type *s* est calculé avec *n* − 1 au dénominateur. Les effectifs, les blancs, la moyenne, l’écart-type, la médiane et la règle de traitement sont disponibles pour les 78 champs. [Statistiques par champ](statistiques_champs.csv)

| Indicateur et unité | n | Vides | Moyenne | s | Médiane |
|---|---:|---:|---:|---:|---:|
| Chiffre d’affaires (milliards USD) | 99 | 0 | 28,36 | 58,43 | 6,82 |
| Résultat net (milliards USD) | 99 | 0 | 2,63 | 7,29 | 0,64 |
| Actifs de clôture (milliards USD) | 99 | 0 | 49,95 | 84,85 | 21,87 |
| Marge nette (%) | 99 | 0 | 17,90 | 70,59 | 9,63 |
| Rendement des actifs (%) | 97 | 2 | 7,13 | 16,17 | 4,94 |
| Scope 1 (millions de t) | 99 | 0 | 6,51 | 19,67 | 0,62 |
| Scope 2 de localisation (millions de t) | 98 | 1 | 0,87 | 2,07 | 0,03 |
| Scope 3 (millions de t) | 74 | 25 | 55,06 | 128,72 | 8,91 |
| Production (millions de boe) | 67 | 32 | 107,28 | 138,27 | 42,48 |
| Intensité de production (kg CO₂e/boe) | 67 | 32 | 21,66 | 14,45 | 18,81 |
| Intensité sur ventes (t CO₂e/MUSD) | 3 | 96 | 54,17 | 65,24 | 16,73 |

La restructuration de la dette de Nostrum en 2023 explique une marge de 695,20 %, qui tire la moyenne vers le haut. Les Scopes 1 et 2 de Holcim sont publiés en tonnes de CO₂, arrondies au million. Ces valeurs sont incluses dans les statistiques des scopes. [Nostrum, rapport annuel 2023](https://www.nostrumoilandgas.com/wp-content/uploads/2024/04/Annual-Report-2023.pdf) · [Holcim, rapport annuel 2025](https://www.holcim.com/sites/holcim/files/docs/27022026-finance-holcim-fy-2025-report-full-en.pdf#page=147)

### Utiliser les données

À l’import, choisir le format UTF-8, le séparateur virgule et le point décimal. Un zéro publié est une valeur. Une cellule vide indique une donnée indisponible ou un champ hors périmètre. Pour une analyse, retenir les lignes renseignées sur les seuls champs utilisés et indiquer l’effectif.

- **Émissions et polluants.** Comparer les mêmes méthodes et vérifier les catégories du Scope 3. Pour 2024, Unilever Indonesia affiche un tiret pour le Scope 2. La valeur de localisation reste vide. [Rapport de durabilité d’Unilever Indonesia 2024, PDF p. 192](https://www.unilever.co.id/files/indonesia-sustainability-report-2024.pdf#page=192)
- **Comptes et ratios.** Vérifier les dates, les unités et le périmètre. Calculer un ratio avec des composantes compatibles. Les champs rapportés au prix du Brent donnent une valeur théorique de production. À prix commun, ils conservent le même classement que les intensités par boe. [EIA, prix spot annuel du Brent, série RBRTE](https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?f=a&n=pet&s=rbrte)
- **Notes et contexte.** Conserver le fournisseur et le millésime des notes. Les lettres CDP se comparent par rang. Étudier les événements par pays et année pour éviter de les compter plusieurs fois. Dans les 37 couples pays–année, l’indicateur d’épidémie vaut toujours 1 et celui de récession toujours 0.

### Hypothèse et résultat

Nous nous attendions à une intensité plus faible chez les producteurs mieux notés. Le jeu contient un seul score ACT numérique vérifié. L’essai ACT sur cinq entreprises provient d’une comparaison de 2023 conservée avec les scripts. Pour le CDP, nous avons rapproché la note 2024 de l’intensité par entreprise et calculé la corrélation de Spearman. Le tableau donne les résultats agrégés de l’analyse initiale. Pour les recalculer, on peut fournir au script un fichier local de notes autorisées avec `--notes-cdp`. [Format du fichier et commande](reproductibilite/README.md#analyse-cdp-avec-des-notes-locales) La valeur *p* est issue d’un test exact par permutation pour l’hypothèse d’une association négative. [Observations de l’essai ACT](reproductibilite/entrees/comparaison_act_2023.csv) · [Méthode de notation CDP 2024](https://cdn.cdp.net/cdp-production/comfy/cms/files/files/000/009/176/original/CDP_Full_Corporate_Scoring_Introduction_2024.pdf#page=8)

| Comparaison | Entreprises | ρ | p unilatérale |
|---|---:|---:|---:|
| ACT, activité 2023, essai exploratoire | 5 | 0,700 | 0,933 |
| CDP, activité 2023, groupe suivi sur quatre ans | 16 | 0,099 | 0,650 |
| CDP, activité 2023, groupe élargi | 19 | −0,006 | 0,494 |
| CDP, moyenne des années comparables, 2021–2024 | 16 | 0,081 | 0,626 |
| CDP, activité 2023, sans PetroReconcavo | 18 | 0,061 | 0,596 |

La comparaison à 19 entreprises donne une corrélation proche de zéro. Les résultats n’appuient pas l’association attendue, y compris avec une moyenne sur trois ou quatre années comparables par entreprise ou après retrait de PetroReconcavo, dont l’inventaire omet les émissions fugitives. Certaines intensités se limitent aux sites opérés alors que les notes concernent le groupe. [PetroReconcavo, rapport de durabilité 2025, notes de l’inventaire 2023](https://www.petroreconcavo.com.br/Download.aspx?Arquivo=fehlacjK2HASlwe7XSe9xg%3D%3D#page=50)

## Perspectives

Nous compléterions d’abord les dates d’exercice et les catégories de Scope 3 à partir des annexes des rapports. Pour prolonger l’analyse, nous chercherions les volumes et les Scopes 1 et 2 des mêmes producteurs en 2025, puis en 2026 après publication. Ajouter le type de contrôle, les dates de l’inventaire et les volumes séparés de pétrole et de gaz aiderait à repérer les changements de périmètre. Un nouveau test ACT demanderait plus de scores du même millésime.

Chaque mise à jour conserverait l’ancienne version. Toute correction indiquerait la source, la page, l’unité et le motif. Un changement de définition serait consigné dans le schéma et le journal de version.

## Sources et fichiers

- [Jeu de données](dataset.csv) et [métadonnées](metadata.csv)
- [Schéma CSVW](dataset.csv-metadata.json) et [statistiques par champ](statistiques_champs.csv)
- [Rapport PDF](rapport_dataset.pdf), [source LaTeX](rapport_dataset.tex) et [guide de reproductibilité](reproductibilite/README.md)

Les sections `source` et `provenance` des métadonnées répertorient les rapports et les registres utilisés. Les autres sources de contexte comprennent les séries sur les manifestations, les événements naturels et le COVID-19. [Métadonnées](metadata.csv) · [Carnegie, Global Protest Tracker](https://gateway.ceip.org/features/global-protest-tracker) · [GDACS](https://www.gdacs.org/) · [NOAA, événements naturels](https://www.ngdc.noaa.gov/hazel/view/hazards/earthquake/search) · [OMS, COVID-19](https://data.who.int/dashboards/covid19/)
