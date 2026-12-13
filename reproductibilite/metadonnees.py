"""Produit le dictionnaire, les sources et les résultats de la version 3."""
import csv
import hashlib
import math
import re
from collections import Counter
from datetime import date
from urllib.parse import urlparse


def ecrire_metadonnees(entrees, dataset_csv, metadata_csv, modele):
    payload = dataset_csv.read_bytes()
    with dataset_csv.open(encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        columns = reader.fieldnames
        dataset = list(reader)
    indexed = {(r["company_id"], int(r["year"])): r for r in dataset}
    count = len(dataset)
    assert len(indexed) == count == 99 and len(columns) == 78
    years = Counter(int(r["year"]) for r in dataset)
    companies = {r["company_id"] for r in dataset}
    assert len(companies) == 37
    dictionary = modele["dictionary"]
    provenance = modele["provenance"]
    date_version = date(2026, 12, 12)
    assert [item[0] for item in dictionary] == columns

    cdp_scores = "https://www.cdp.net/en/data/scores-2024"
    cdp_methods = "https://cdn.cdp.net/cdp-production/comfy/cms/files/files/000/009/176/original/CDP_Full_Corporate_Scoring_Introduction_2024.pdf#page=8"
    cdp_terms = "https://www.cdp.net/en/terms-and-conditions"
    wba_sheet = "https://www.worldbenchmarkingalliance.org/sites/default/files/2026-06/Datasheet_2023-Oil-and-Gas-Benchmark-17-July.xlsx"
    petro_report = "https://www.petroreconcavo.com.br/Download.aspx?Arquivo=fehlacjK2HASlwe7XSe9xg%3D%3D#page=50"
    ford_report = "https://www.ford.com/acslibs/content/dam/na/ford/en_us/documents/corporate/reports/2026-sustainability-statement.pdf#page=53"
    unilever_report = "https://www.unilever.co.id/files/indonesia-sustainability-report-2024.pdf#page=192"
    arcelor_report = "https://cdn.arcelormittal.com/media/12gardry/2025-sd-report-22-april-2026-final-upload.pdf#page=27"
    holcim_report = "https://www.holcim.com/sites/holcim/files/docs/27022026-finance-holcim-fy-2025-report-full-en.pdf#page=147"
    brent = "https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?f=a&n=pet&s=rbrte"

    metadata_headers = [
        "section", "key", "label", "description", "value", "data_type", "unit",
        "year_start", "year_end", "company_id", "company_name", "country",
        "source_file", "source_location", "source_url", "records_present", "records_total",
    ]
    metadata = []

    def add(section, key, label, description="", **fields):
        assert set(fields) <= set(metadata_headers)
        metadata.append(dict(section=section, key=key, label=label, description=description, **fields))

    first_year, last_year = min(years), max(years)
    add("dataset", "title", "Durabilité et performance des entreprises", "Jeu de données du projet étudiant. Données financières, inventaires d’émissions, notes de durabilité et contexte du pays du siège.", value="dataset.csv",
        year_start=first_year, year_end=last_year)
    add("dataset", "version", "Version des données", "Édition diffusable sans notes CDP.", value="3", data_type="integer", source_file=dataset_csv.name)
    add("dataset", "release_date", "Date de préparation des fichiers", "Date de préparation de la version. Les années d’observation figurent dans year.", value=date_version.isoformat(), data_type="date")
    add("dataset", "creator", "Équipe du projet étudiant", "Attribution collective du jeu de données.")
    add("dataset", "citation", "Citation conseillée", value=f"Équipe du projet étudiant ({date_version.year}). Durabilité et performance des entreprises, 2021–2025. Version 3, édition sans notes CDP. Jeu de données CSV et métadonnées.")
    add("dataset", "primary_key", "Clé entreprise-année", "Une ligne représente une entité de reporting pour une année. Utiliser conjointement company_id et year. L’identifiant est propre au projet.", value="company_id,year")
    for key, label, value, unit in (
        ("observations", "Observations", count, "lignes entreprise-année"),
        ("companies", "Entités de reporting", len(companies), "entités"),
        ("countries", "Pays et territoires de référence", len({r["country"] for r in dataset}), "codes ISO alpha-3"),
        ("fields", "Variables", len(columns), "colonnes"),
        ("blank_cells", "Cellules vides", sum(v == "" for r in dataset for v in r.values()), "cellules"),
    ):
        description = "Le total inclut les champs hors périmètre et les notes CDP retirées de cette édition." if key == "blank_cells" else ""
        add("dataset", key, label, description, value=value, data_type="integer", unit=unit)
    add("dataset", "format", "Format des deux fichiers", "En-tête unique, délimiteur virgule, guillemet double, point décimal et dates AAAA-MM-JJ. Les noms de champs sont en anglais et certaines notes de source conservent leur langue d’origine.", value="CSV UTF-8")
    add("dataset", "missing_values", "Valeurs vides et zéros", "Une cellule vide signale une donnée manquante, non documentée ou hors périmètre. Un zéro représente une valeur enregistrée ou un critère d’événement évalué et absent. Garder les cellules vides distinctes des zéros.")
    add("dataset", "sha256", "Empreinte de dataset.csv", "Empreinte SHA-256 du fichier complet pour vérifier la version.", value=hashlib.sha256(payload).hexdigest())
    add("dataset", "metadata_usage", "Lecture des métadonnées",
        "Filtrer section=field pour le dictionnaire, section=source pour les sources, section=provenance pour les pièces justificatives. key désigne le champ ou la règle. records_present compte les cellules renseignées, zéros compris. Les bornes des fiches de champs sont les premières et dernières années renseignées, avec des lacunes possibles.")
    add("dataset", "provenance_join", "Liaison des références au jeu de données",
        "Relier les références entreprise-année par company_id et year_start. Relier les références contextuelles sans company_id par country et year_start. Une observation peut avoir plusieurs sources. Les contrôles de sélection sans identifiant décrivent des entreprises évaluées à part. Les notes anciennes et valeurs d’origine servent à retracer les corrections. La valeur de référence pour l’analyse figure dans dataset.csv.")
    add("dataset", "reuse", "Conditions de réutilisation",
        "Les droits dépendent de la source. Les notes CDP sont réservées à un usage autorisé et ne sont pas distribuées avec cette édition. Conserver les attributions.", source_url=cdp_terms)
    add("dataset", "sampling", "Échantillon de convenance",
        "Le jeu couvre des producteurs de pétrole et de gaz et des entreprises d’autres secteurs. La disponibilité des données varie selon l’année et le secteur.")
    add("dataset", "edition", "Édition diffusable sans notes CDP",
        "Les notes CDP sont réservées à un usage autorisé et ne sont pas distribuées avec cette édition.", value="sans_cdp")

    for year, n in sorted(years.items()):
        sample = [r for r in dataset if int(r["year"]) == year]
        add("coverage", "year", f"Observations {year}",
            f"{sum(bool(r['production_boe']) for r in sample)} lignes avec un volume de production de pétrole et de gaz, {sum(bool(r['cdp_climate_score']) for r in sample)} avec note CDP et {sum(bool(r['scope_3_emissions']) for r in sample)} avec Scope 3.",
            year_start=year, year_end=year, records_present=n, records_total=count)
    for group, label in [
        ("amont_2021_2024", "Producteurs suivis de 2021 à 2024"),
        ("amont_cdp_2023_extension", "Producteurs supplémentaires en 2023"),
        ("Dataset_", "Série Dataset_"),
        ("data_set", "Série data_set"),
        ("ing_données_", "Série ing_données_"),
        ("donnees", "Série donnees"),
    ]:
        sample = [r for r in dataset if r["source_group"] == group]
        active_years = [int(r["year"]) for r in sample]
        add("coverage", group, label, f"{len({r['company_id'] for r in sample})} entités dans ce groupe source.",
            year_start=min(active_years), year_end=max(active_years), records_present=len(sample), records_total=count)
    starts = [r["financial_period_start"] for r in dataset if r["financial_period_start"]]
    ends = [r["financial_period_end"] for r in dataset if r["financial_period_end"]]
    add("coverage", "financial_period_dates", "Dates d’exercice documentées",
        f"Dates renseignées du {min(starts)} au {max(ends)}. Pour les 32 autres observations, seule l’année est renseignée.",
        year_start=2021, year_end=2024, records_present=len(ends), records_total=count)
    add("coverage", "cdp_climate_score", "Couverture des notes CDP",
        "Les notes CDP sont réservées à un usage autorisé et ne sont pas distribuées avec cette édition.", records_present=0, records_total=count, source_url=cdp_scores)
    add("coverage", "wba_act_score", "Couverture du score ACT vérifié",
        "Le score ACT numérique correspond à Occidental Petroleum. Les notes ACT Core et les scores transmis sur 100 ont leur propre référentiel. Un seul score ACT numérique est insuffisant pour tester l’hypothèse entre entreprises.",
        year_start=2023, year_end=2023, records_present=1, records_total=count, source_url=wba_sheet)

    for original_name, row_count, sha256 in modele["sources"]:
        sample = [r for r in dataset if r["source_file"] == original_name]
        assert len(sample) == row_count
        observed = [int(r["year"]) for r in sample]
        add("source", "input_file", original_name,
            "Fichier d’origine identifié par son empreinte SHA-256. Les références aux rapports sous-jacents figurent dans les lignes de provenance.",
            value=sha256, year_start=min(observed), year_end=max(observed), source_file=original_name,
            records_present=row_count, records_total=count)

    for key, label, description, start, end, url in [
        ("issuer_finance", "Rapports annuels et comptes consolidés", "Comptes audités ou transmis dans les contributions d’équipe. Les pièces émetteurs et les emplacements sont indexés par entreprise et année.", 2021, 2025, ""),
        ("issuer_environment", "Inventaires des émetteurs", "Rapports de durabilité, annexes ESG, questionnaires CDP et, selon l’entreprise, registres de production des régulateurs.", 2021, 2025, ""),
        ("cdp", "CDP Scores and A Lists 2024", "Notes Climate Change publiques des groupes. Année d’observation 2023, année d’évaluation 2024.", 2024, 2024, cdp_scores),
        ("wba", "World Benchmarking Alliance Oil and Gas Benchmark 2023", "Source du score global vérifié et du score ACT numérique. Les scores transmis par l’équipe sont documentés séparément.", 2023, 2023, wba_sheet),
        ("anh", "ANH, production gazière colombienne", "Production fiscalisée 2023 des champs gaziers exploités par Canacol. Les composantes et la conversion sont détaillées dans la provenance.", 2023, 2023,
         "https://anh.gov.co/documents/23472/Producci%C3%B3n_Fiscalizada_Gas_2023.xlsx"),
        ("anp", "ANP, production pétrolière et gazière brésilienne", "Production par puits et par opérateur utilisée pour Enauta et pour vérifier PetroReconcavo.", 2023, 2023,
         "https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/fase-de-desenvolvimento-e-producao"),
        ("eia", "U.S. Energy Information Administration, prix Brent", "Moyenne annuelle du prix spot Brent Europe. Entrée du proxy de valeur de production pour le sous-échantillon amont.", 2021, 2024, brent),
        ("ecb", "Banque centrale européenne, taux EUR/USD", "Conversions de comptes publiés en EUR. Les taux des autres devises et les sources sont détaillés par observation.", 2024, 2025,
         "https://data.ecb.europa.eu/data/datasets/EXR/EXR.A.USD.EUR.SP00.A"),
        ("world_bank", "Banque mondiale, World Development Indicators", "Série NY.GDP.MKTP.KD.ZG et calcul de la contraction annuelle. Les sources nationales complémentaires figurent dans la provenance.", 2021, 2025,
         "https://data.worldbank.org/indicator/NY.GDP.MKTP.KD.ZG"),
        ("ucdp", "Uppsala Conflict Data Program", "Violence étatique géolocalisée reliée aux conflits actifs et données de manifestations selon la couverture.", 2021, 2025,
         "https://ucdp.uu.se/downloads/"),
        ("carnegie", "Carnegie Global Protest Tracker", "Éléments d’attestation de manifestations. Des sources nationales complètent certains pays-années.", 2021, 2025,
         "https://gateway.ceip.org/features/global-protest-tracker"),
        ("gdacs", "Global Disaster Alert and Coordination System", "Alertes majeures utilisées avec les catalogues NOAA et les sources nationales. Voir les lignes de provenance pour chaque pays-année.", 2022, 2025,
         "https://www.gdacs.org/"),
        ("who", "OMS, données COVID-19", "Source d’activité épidémique complétée par des bulletins sanitaires nationaux. Couverture variable selon le pays et l’année.", 2021, 2024,
         "https://srhdpeuwpubsa.blob.core.windows.net/whdh/COVID/WHO-COVID-19-global-data.csv"),
        ("jisdor", "Bank Indonesia, JISDOR", "Série quotidienne de change IDR/USD fournie dans donnees.xlsx, feuille metadonnees.", 2024, 2024,
         "https://www.bi.go.id/en/statistik/informasi-kurs/jisdor/default.aspx"),
    ]:
        add("source", key, label, description, year_start=start, year_end=end, source_url=url)

    for field, label, definition in [
        ("scope1_2_intensity_kgco2e_per_boe", "Intensité des émissions par unité produite", "Calculer 1 000 × (Scope 1 + Scope 2 de localisation) ÷ production annuelle en boe. Employer une production et un inventaire de même période et de périmètre opérationnel comparable. Les 67 ratios ont été vérifiés à partir de leurs composantes."),
        ("emissions_intensity", "Intensité sur chiffre d’affaires observé", "Calculer (Scope 1 + Scope 2 de localisation) ÷ chiffre d’affaires en millions USD lorsque la concordance des périodes et périmètres est documentée. Disponible pour trois observations."),
        ("emissions_intensity_indicative_tco2e_per_musd", "Intensité indicative sur chiffre d’affaires", "Lire indicative_scope_2_basis et financial_basis. Le numérateur peut employer le Scope 2 de marché ou un cumul publié, et les périmètres peuvent différer."),
        ("upstream_revenue_brent_proxy_usd", "Valeur de production au prix Brent", "Calculer production en boe × prix Brent annuel en USD/bbl. Cette valeur est une approximation uniforme du volume valorisé, y compris pour le gaz. Le chiffre d’affaires observé et le bénéfice ont leurs propres champs."),
        ("emissions_intensity_brent_proxy_tco2e_per_musd", "Intensité rapportée à la valeur de production", "Calculer (Scope 1 + Scope 2 de localisation) ÷ valeur Brent de la production en millions USD. La valeur Brent sert à une comparaison indicative entre producteurs."),
        ("profit_margin_pct", "Marge nette", "Calculer 100 × résultat net ÷ chiffre d’affaires. Utiliser les montants de même exercice et de même devise."),
        ("return_on_assets_pct", "Rentabilité des actifs", "Calculer 100 × résultat net ÷ moyenne des actifs d’ouverture et de clôture. Laisser vide si le périmètre des comptes est incompatible."),
        ("fx_lcu_per_usd", "Normalisation monétaire", "Diviser les montants en devise native par le taux exprimé en unités de devise par USD. Les taux annuels normalisent les comparaisons en dollars courants. Les montants natifs restent disponibles pour un examen comptable."),
        ("scope_1_share_pct", "Parts recalculées des scopes", "Pour les trois colonnes scope_1_share_pct, scope_2_share_pct et scope_3_share_pct, rapporter chaque scope à la somme documentée des scopes retenus. Les colonnes *_share_reported_pct conservent les parts transmises et peuvent employer une autre base."),
        ("recession_event", "Événements pays-année", "Les indicateurs décrivent le pays du siège de référence. Plusieurs entreprises peuvent partager la même observation pays-année. Dans ce jeu, une récession correspond à une contraction annuelle du PIB réel."),
    ]:
        add("method", field, label, definition)
    add("method", "cdp_ordinal", "Utilisation de la note CDP",
        "La note est ordinale. La méthode CDP évalue la communication d’informations, la sensibilisation, la gestion et le leadership. Pour le test de rang, ordonner de D− à A selon D−, D, C−, C, B−, B, A−, A. La note porte sur le groupe et le périmètre d’intensité peut être plus étroit.",
        year_start=2024, year_end=2024, source_url=cdp_methods)
    add("method", "cdp_2023_filter", "Sélection de la comparaison 2023",
        "Retenir les producteurs de pétrole et de gaz ayant une intensité et une note CDP 2024 pour l’activité 2023. Utiliser scope1_2_intensity_kgco2e_per_boe. Le test de Spearman compare les rangs, avec permutations exactes tenant compte des ex æquo et une hypothèse directionnelle négative.",
        year_start=2023, year_end=2023)
    add("method", "cdp_comparable_years", "Sélection des années comparables",
        "Partir des 16 producteurs suivis de 2021 à 2024. Relier la note CDP 2024 des lignes 2023 par company_id. Calculer une moyenne arithmétique des intensités annuelles sur les années listées dans section=comparable_years pour chaque entité. Neuf entreprises contribuent trois années et sept en contribuent quatre.",
        year_start=2021, year_end=2024)
    add("limitation", "cdp_non_diffuse", "Notes CDP non diffusées",
        "Les notes CDP sont réservées à un usage autorisé et ne sont pas distribuées avec cette édition. Les corrélations CDP du rapport sont des résultats agrégés de l’analyse initiale.",
        source_url=cdp_terms)

    for key, label, description, period, url in [
        ("scope_3_coverage", "Catégories de Scope 3", "Un total déclaré peut couvrir une partie des catégories. Examiner scope_3_categories_reported et scope_3_coverage avant de comparer. Les catégories sont énumérées sur 44 lignes.", (2021, 2025), ""),
        ("scope_2_ranges", "Méthodes du Scope 2", "Le Scope 2 de localisation est distinct du Scope 2 de marché. Pour Range Resources, la méthode de localisation est déduite des références AXPC. Le champ scope_2_method indique la méthode ou la nature de la preuve.", (2021, 2024), ""),
        ("unilever_indonesia_2024", "Scope 2 d’Unilever Indonesia", "L’émetteur présente un tiret pour 2024. La valeur de localisation reste vide.", (2024, 2024), unilever_report),
        ("petroreconcavo_2023", "Inventaire 2023 de PetroReconcavo", "L’inventaire de Scope 1 exclut les émissions fugitives. Le cas est inclus dans la comparaison 2023, avec un résultat de sensibilité dans les métadonnées.", (2023, 2023), petro_report),
        ("holcim_amrize", "Unités et périmètre de Holcim", "Les Scopes 1 et 2 de Holcim sont publiés en tonnes de CO₂, arrondies au million et avec une couverture de 98 %. Le périmètre Amrize diffère selon les états. La rentabilité des actifs est vide pour ces deux années.", (2024, 2025), holcim_report),
        ("ford_restatement", "Comparatif retraité de Ford", "Les Scopes 1 à 3 et les intensités de Ford s’appuient sur le millésime de publication 2026. Les parts de scopes soumises conservent le calcul et la source d’origine.", (2024, 2025), ford_report),
        ("arcelormittal_scope_3", "Scope 3 d’ArcelorMittal", "L’inventaire 2025 couvre davantage de catégories que celui de 2024. Interpréter la variation avec les listes de catégories.", (2024, 2025), arcelor_report),
        ("production_boundary", "Comparabilité des volumes de production", "Des inventaires couvrent des actifs sélectionnés. Les deux premiers volumes Diamondback sont approchés à partir d’intensités publiées. Les changements de périmètre et les acquisitions motivent les exclusions de certaines années.", (2021, 2024), ""),
    ]:
        add("limitation", key, label, description, year_start=period[0], year_end=period[1], source_url=url)

    field_descriptions = {
        "source_group": "Code de provenance ou de suivi. amont_2021_2024 désigne les 16 producteurs de pétrole et de gaz suivis de 2021 à 2024. amont_cdp_2023_extension désigne les trois producteurs supplémentaires observés en 2023.",
        "production_boe": "Production annuelle de pétrole et de gaz en barils équivalent pétrole sur le périmètre documenté.",
        "financial_basis": "Nature des comptes et périmètre financier, avec les limites connues.",
        "scope_1_emissions": "Émissions directes du périmètre de la source. Généralement en tCO₂e. Holcim publie en tCO₂ avec couverture et arrondi documentés.",
        "scope_2_emissions": "Émissions indirectes selon la méthode de localisation. Généralement en tCO₂e. Holcim publie en tCO₂. La colonne scope_2_market_tco2e fournit les valeurs de marché.",
        "matched_subset": "Indicateur de sous-ensemble issu du codage de recherche. Consulter boundary_note pour connaître le périmètre de chaque observation et utiliser source_group pour sélectionner l’échantillon.",
        "particulate_matter_tonnes": "Masse de particules dans l’air telle que déclarée. Les tailles de particules et périmètres dépendent de la source.",
        "source_location": "Feuille et ligne Excel, ligne CSV ou emplacement dans la source publiée.",
        "data_source": "Références synthétiques de la ligne. Les liens détaillés et les corrections figurent dans la section provenance de metadata.csv.",
    }
    for field, kind, unit, desc, available in dictionary:
        populated = [int(r["year"]) for r in dataset if r[field] != ""]
        assert len(populated) == available, field
        add("field", field, field, field_descriptions.get(field, desc), data_type=kind, unit=unit,
            year_start=min(populated, default=""), year_end=max(populated, default=""), records_present=available, records_total=count)

    with (entrees / "annees_comparables.csv").open(newline="", encoding="utf-8") as file:
        comparison = list(csv.DictReader(file))
    assert len(comparison) == 16
    for r in comparison:
        company_id = r["company_id"]
        selected_years = [int(year) for year in r["years_used"].split(" | ")]
        intensities = [float(indexed[company_id, year]["scope1_2_intensity_kgco2e_per_boe"]) for year in selected_years]
        assert len(intensities) == int(r["n_years_used"])
        assert math.isclose(sum(intensities) / len(intensities), float(r["mean_comparable_years_intensity_kgco2e_per_boe"]), rel_tol=1e-12)
        year_labels = ", ".join(map(str, selected_years))
        description = f"Années incluses ({year_labels})."
        if r["year_exclusion_reason"]:
            omitted_year, _, exclusion = r["year_exclusion_reason"].partition(" — ")
            description += f" Année exclue ({omitted_year}). {exclusion}"
        if r["comparability_note"]:
            description += " " + r["comparability_note"]
        add("comparable_years", "scope1_2_intensity_kgco2e_per_boe", "Moyenne des années retenues", description,
            value=r["mean_comparable_years_intensity_kgco2e_per_boe"], data_type="decimal", unit="kgCO₂e/boe",
            year_start=min(selected_years), year_end=max(selected_years), company_id=company_id, company_name=r["company_name"],
            country=indexed[company_id, 2023]["country"], records_present=len(selected_years), records_total=4)

    for kind, name, year, company_id, key, value, unit, original_file, locator, urls, note in provenance:
        if kind == "série change soumise":
            continue
        if isinstance(value, str) and re.search(r"(?:/home/|/Users/|file://|[A-Z]:\\)", value):
            value = "Référence locale présente dans le fichier d’origine."
        record = indexed.get((company_id, year))
        if kind == "contexte pays-année":
            country, name = name, None
        else:
            country = record["country"] if record else None
        for url in re.split(r"\s*;\s+(?=https?://)", urls or ""):
            add("provenance", key, kind, note, value=value, unit=unit, year_start=year, year_end=year,
                company_id=company_id, company_name=name, country=country, source_file=original_file,
                source_location=locator, source_url=url)

    with metadata_csv.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=metadata_headers)
        writer.writeheader()
        writer.writerows(metadata)

    with metadata_csv.open(encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        saved = list(reader)
        assert reader.fieldnames == metadata_headers
    assert len(saved) == len(metadata)
    assert all(None not in row and None not in row.values() for row in saved)
    assert [r["key"] for r in saved if r["section"] == "field"] == columns
    for row in saved:
        url = row["source_url"]
        if url:
            parsed = urlparse(url)
            assert parsed.scheme in ("https", "http") and parsed.hostname and not re.search(r"\s", url), url
        if row["company_id"]:
            assert (row["company_id"], int(row["year_start"])) in indexed
        if row["year_end"]:
            assert int(row["year_start"]) <= int(row["year_end"])
    assert sum(bool(r["source_url"]) and r["section"] == "provenance" for r in saved) >= 2300
    assert all(sample["company_id"] in {r["company_id"] for r in saved if r["key"] == "cdp_climate_score" and r["source_url"]}
               for sample in dataset if sample["cdp_climate_score"])
    assert all(
        math.isclose(float(r["scope1_2_intensity_kgco2e_per_boe"]),
                     1000 * (float(r["scope_1_emissions"]) + float(r["scope_2_emissions"])) / float(r["production_boe"]),
                     rel_tol=1e-10)
        for r in dataset if r["production_boe"]
    )
