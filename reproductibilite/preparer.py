"""Construit la version 3 à partir des observations normalisées et des relevés."""
import csv
import json
import math
from decimal import Decimal

def preparer(entrees, fichier_csv):
    model = json.loads((entrees / "observations_normalisees.json").read_text(encoding="utf-8"))
    fields = model["fields"]
    original = [dict(zip(fields, r, strict=True)) for r in model["records"]]
    records = {(r["company_name"], r["year"]): r.copy() for r in original}
    dictionary = {line[0]: line for line in model["dictionary"]}
    prior_name = "dataset_equipe_2021_2025_enrichi.csv"
    canacol_filings = "https://canacolenergy.com/site/assets/files/4055/21_03_2024_-_cnefs_dec_31-_2023.pdf"
    canacol_aif = "https://canacolenergy.com/site/assets/files/4055/21_03_2024_-_cneaif_dec_31-_2023.pdf"
    anh_gas = "https://anh.gov.co/documents/23472/Producci%C3%B3n_Fiscalizada_Gas_2023.xlsx"
    canacol_scope = "https://canacolenergy.com/site/assets/files/4187/reporte_integrado_asg_2024_canacol_vf_9jun_1.pdf#page=89"
    canacol_scorecard = "https://canacolenergy.com/site/assets/files/4189/scorecard_en_2024_vf3junio.pdf#page=3"
    original_keys = set(records)
    changes = set()

    def value_text(value):
        if isinstance(value, bool):
            return str(value).lower()
        if isinstance(value, float) and "e" in str(value):
            return format(Decimal(str(value)), "f")
        return str(value) if value is not None else ""

    def event(kind, row, field, value, *, unit=None, file=None, url=None, locator=None, note=None):
        if url:
            assert url.startswith("https://"), url
        if unit is None and field in dictionary:
            unit = dictionary[field][2]
        model["provenance"].append([
            kind, row["company_name"], row["year"], row["company_id"], field,
            value_text(value), unit, file, locator, url, note,
        ])

    def put(row, field, value, *, url=None, locator, note=None, unit=None, derived=False):
        old = row[field]
        assert field in dictionary and value is not None
        if old == value:
            return
        if old is not None:
            key = (row["company_name"], row["year"])
            assert key in original_keys, (key, field)
            changes.add((key, field))
            event("ancienne valeur v2", row, field, old, file=prior_name, locator="CSV enrichi, version précédente")
        row[field] = value
        event("calcul v3" if derived else "complément v3", row, field, value,
              url=url, locator=locator, note=note, unit=unit)

    def patch(name):
        return json.loads((entrees / f"releves_{name}.json").read_text(encoding="utf-8"))

    def amount_usd(value, rate):
        if rate == 1:
            return value
        return float(Decimal(str(value)) / Decimal(str(rate)))

    def apply_finance(row, p):
        url, loc, note = p["source_url"], p["locator"], p["note"]
        currency = p["currency"]
        year = row["year"]
        for field, value in {
            "native_currency": currency, "currency": "USD",
            "financial_period_start": f"{year}-01-01", "financial_period_end": f"{year}-12-31",
            "financial_basis": f"Comptes consolidés. {note}",
        }.items():
            if row[field] is None or field == "financial_basis":
                put(row, field, value, url=url, locator=loc)
        rate = p["fx_lcu_per_usd"]
        put(row, "fx_lcu_per_usd", rate, url=p.get("fx_source_url") or url,
            locator="Moyenne annuelle, monnaie d’origine par USD" if rate != 1 else loc)
        for native, usd in (
            ("revenue_native", "revenue"), ("net_income_native", "net_income"),
            ("total_assets_native", "total_assets"), ("assets_opening_native", "assets_opening_usd"),
        ):
            val = p[native]
            if val is None:
                continue
            source = (p.get("opening_assets_source_url") or url) if native == "assets_opening_native" else url
            position = p.get("opening_assets_locator", "Bilan consolidé à l’ouverture") if native == "assets_opening_native" else loc
            restated_opening = native == "assets_opening_native" and row["company_name"] == "Vår Energi" and year == 2021
            put(row, native, val, unit=currency, url=source, locator=position,
                note=note if native != "assets_opening_native" or restated_opening else None, derived=restated_opening)
            put(row, usd, amount_usd(val, rate), unit="USD", url=source,
                locator=f"{native} ÷ fx_lcu_per_usd", derived=True)
        put(row, "profit_margin_pct", 100 * row["net_income_native"] / row["revenue_native"],
            locator="100 × net_income_native ÷ revenue_native", derived=True)
        if row["assets_opening_native"] and row["total_assets_native"]:
            put(row, "return_on_assets_pct",
                200 * row["net_income_native"] / (row["assets_opening_native"] + row["total_assets_native"]),
                locator="100 × résultat net / actif moyen sur le même référentiel", derived=True)

    for p in patch("finance"):
        apply_finance(records[p["company_name"], p["year"]], p)

    for p in patch("ouverture"):
        row = records[p["company_name"], p["year"]]
        amount = p["assets_opening_native"]
        rate = row["fx_lcu_per_usd"]
        assert row["native_currency"] == p["currency"] and math.isclose(rate, p["fx_lcu_per_usd"])
        put(row, "assets_opening_native", amount, unit=p["currency"], url=p["source_url"],
            locator=p["locator"], note=p["note"], derived=bool(p["base_source_url"]))
        if p["base_source_url"]:
            event("référence complémentaire v3", row, "assets_opening_native", None, url=p["base_source_url"],
                  locator="Bilan 2020 de départ pour le calcul de l’actif d’ouverture retraité")
        put(row, "assets_opening_usd", amount_usd(amount, rate),
            locator="assets_opening_native ÷ fx_lcu_per_usd", derived=True)
        if row["company_name"] != "Holcim":
            put(row, "return_on_assets_pct", 200 * row["net_income_native"] / (amount + row["total_assets_native"]),
                locator="100 × résultat net / actif moyen sur le même référentiel", derived=True)

    for p in patch("emissions"):
        row = records[p["company_name"], p["year"]]
        if p.get("field") in (None, "verification_note", "scope_2_location_disclosure"):
            event("vérification v3", row, p.get("field") or "scope_2_emissions", p.get("value"),
                  url=p["source_url"], locator=p["locator"], note=p.get("note"), unit=p.get("unit"))
            continue
        if (row["company_name"], row["year"], p["field"]) == ("Energean", 2024, "particulate_matter_tonnes"):
            event("divergence documentaire v3", row, p["field"], p["value"], url=p["source_url"],
                  locator=p["locator"], note=p["note"], unit=p["unit"])
            continue
        put(row, p["field"], p["value"], url=p["source_url"], locator=p["locator"], note=p.get("note"), unit=p.get("unit"),
            derived=p["field"] in ("emissions_intensity", "emissions_intensity_indicative_tco2e_per_musd"))

    ford = records["Ford Motor", 2024]
    if ford["scope_2_emissions"] == 2_174_000:
        assert [ford[f] for f in ("scope_1_emissions", "scope_2_market_tco2e", "scope_3_emissions")] == [921_000, 1_281_000, 354_140_000]
        ford_url = "https://www.ford.com/acslibs/content/dam/na/ford/en_us/documents/corporate/reports/2026-sustainability-statement.pdf#page=53"
        assert math.isclose(ford["emissions_intensity"], 1e6 * (ford["scope_1_emissions"] + ford["scope_2_emissions"]) / ford["revenue"])
        assert math.isclose(ford["emissions_intensity_indicative_tco2e_per_musd"],
                            1e6 * (ford["scope_1_emissions"] + ford["scope_2_market_tco2e"]) / ford["revenue"])
        total = sum(ford[f] for f in ("scope_1_emissions", "scope_2_emissions", "scope_3_emissions"))
        for number in (1, 2, 3):
            put(ford, f"scope_{number}_share_pct", 100 * ford[f"scope_{number}_emissions"] / total,
                url=ford_url, locator="Part du total déclaré avec Scope 2 localisation et quatre catégories Scope 3", derived=True)
        # Les parts déclarées restent rattachées à l'ancien périmètre d'émissions.

    with (entrees / "composantes_production.csv").open(newline="", encoding="utf-8") as file:
        gas_components = [r for r in csv.DictReader(file) if r["company"] == "Canacol Energy"
                          and r["asset"].upper() != "RANCHO HERMOSO"]
    assert all(r["unit"] == "MMscf" and r["source_id"] == "anh_gas" for r in gas_components)
    canacol_volume = math.fsum(float(r["reported_or_aggregated_volume"]) for r in gas_components)
    canacol = {
        "company_name": "Canacol Energy", "official_name": "Canacol Energy Ltd.", "country": "CAN",
        "status": "include", "note": "Champs gaziers colombiens opérés et bureaux. Rancho Hermoso est exclu des émissions et de la production. Le ratio reconstruit reproduit 9,58 kgCO₂e/boe publié par l’émetteur.",
        "production_boe": canacol_volume * 1000 / 5.7, "scope_1_emissions": 111151.7, "scope_2_emissions": 28.5,
        "production_url": anh_gas, "scope_1_url": canacol_scope, "scope_2_url": canacol_scorecard,
        "locators": {
            "production": "ANH, somme des champs gaziers exploités hors Rancho Hermoso, en MMscf × 1000 ÷ 5,7",
            "scope_1": "Rapport intégré ESG 2024, inventaire comparatif 2023 des champs gaziers exploités",
            "scope_2": "Scorecard ESG 2024, localisation 2023. Méthode de localisation validée par la consommation et le facteur réseau",
        },
    }

    def new_upstream_row(p):
        name = p["company_name"]
        row = dict.fromkeys(fields)
        row["company_name"], row["year"] = name, 2023
        row["company_id"] = "upstream-cdp-" + "-".join(name.lower().split())
        assert (name, 2023) not in records
        records[name, 2023] = row
        values = {
            "country": p["country"], "sector": "oil and gas upstream operations", "source_group": "amont_cdp_2023_extension",
            "scope_1_emissions": p["scope_1_emissions"], "scope_2_emissions": p["scope_2_emissions"],
            "production_boe": p["production_boe"],
            "scope_2_method": p.get("scope_2_method", "location_based_explicit"),
            "boundary_note": p["note"], "matched_subset": p.get("matched_subset", name == "Canacol Energy"),
            "company_name_reported": p["official_name"], "sector_reported": "oil and gas upstream operations",
            "source_file": p.get("source_file", "Sources officielles, voir Provenance"),
            "source_location": p["locators"]["production"],
            "data_source": "CDP_2024 | données d’activité et d’émissions 2023 | compléments v3",
            "notes": "Extension de la comparaison CDP 2024 sur l’activité 2023.",
        }
        sources = {
            "scope_1_emissions": (p["scope_1_url"], p["locators"]["scope_1"]),
            "scope_2_emissions": (p["scope_2_url"], p["locators"]["scope_2"]),
            "scope_2_method": (p["scope_2_url"], p["locators"]["scope_2"]),
            "production_boe": (p["production_url"], p["locators"]["production"]),
            "country": (canacol_filings + "#page=12", "Note 1, siège à Calgary") if name == "Canacol Energy" else
                (p.get("country_url", p["scope_1_url"]), p.get("country_locator", p["official_name"])),
        }
        for field, value in values.items():
            url, loc = sources.get(field, (None, "Sélection 2023, voir mesures sourcées"))
            put(row, field, value, url=url, locator=loc)
        ratio = (row["scope_1_emissions"] + row["scope_2_emissions"]) * 1000 / row["production_boe"]
        put(row, "scope1_2_intensity_kgco2e_per_boe", ratio, locator="1000 × (Scope 1 + Scope 2 localisation) ÷ boe", derived=True)
        for field in ("country_name", "armed_conflict_event", "civil_unrest_event", "natural_disaster_event",
                      "epidemic_event", "recession_event", "real_gdp_growth_pct"):
            context = country_context[row["country"], 2023]
            val = context[field]
            if val in ("", "NA"):
                continue
            if field != "country_name":
                val = float(val) if field == "real_gdp_growth_pct" else int(val)
            evidence_field = "recession_event" if field == "real_gdp_growth_pct" else field
            entry = country_sources.get((row["country"], 2023, evidence_field), {})
            put(row, field, val, url=entry.get("source_url"),
                locator=entry.get("locator") or "Contexte pays-année du projet",
                note=entry.get("note"))
        rate = 82.49
        put(row, "brent_benchmark_usd_per_bbl", rate, url="https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=pet&s=rbrte&f=a",
            locator="Série EIA Brent Europe, 2023, moyenne annuelle")
        put(row, "upstream_revenue_brent_proxy_usd", row["production_boe"] * rate,
            locator="production_boe × brent_benchmark_usd_per_bbl", derived=True)
        put(row, "emissions_intensity_brent_proxy_tco2e_per_musd",
            (row["scope_1_emissions"] + row["scope_2_emissions"]) * 1e6 / row["upstream_revenue_brent_proxy_usd"],
            locator="(Scope 1 + Scope 2 localisation) / MUSD du proxy Brent", derived=True)
        return row

    with (entrees / "contexte_pays.csv").open(newline="", encoding="utf-8") as file:
        country_context = {(r["country"], int(r["year"])): r for r in csv.DictReader(file)}
    with (entrees / "provenance_contexte.csv").open(newline="", encoding="utf-8") as file:
        country_sources = {(r["country"], int(r["year"]), r["field"]): r for r in csv.DictReader(file)}

    canacol_row = new_upstream_row(canacol)
    assert round(canacol_row["scope1_2_intensity_kgco2e_per_boe"], 2) == 9.58
    for field, value in {
        "scope_3_emissions": 3860115, "nox_tonnes": 869, "sox_tonnes": 0, "voc_tonnes": 0,
        "particulate_matter_tonnes": 12, "methane_tonnes": 720.16,
    }.items():
        put(canacol_row, field, value, url=canacol_scorecard,
            locator="Scorecard ESG 2024, colonne 2023, inventaire et autres émissions atmosphériques")
    put(canacol_row, "scope_3_coverage", "Total du scorecard ESG. Les activités couvertes par le Scope 3 peuvent dépasser les champs gaziers retenus pour l’intensité.",
        url=canacol_scorecard, locator="Scorecard ESG 2024, colonne 2023")
    for component in gas_components:
        event("composante production v3", canacol_row, "production_boe", component["reported_or_aggregated_volume"],
              unit="MMscf", url=anh_gas, locator=f"{component['source_locator']}, {component['asset']}", note=component["operator"])
    event("convention v3", canacol_row, "production_boe", 5.7, unit="Mscf/boe", url=canacol_aif + "#page=11",
          locator="Annual Information Form 2023, conversion gaz → boe")
    event("contrôle v3", canacol_row, "scope1_2_intensity_kgco2e_per_boe", 9.58, unit="kgCO₂e/boe",
          url="https://canacolenergy.com/site/assets/files/4070/english-report_final_2023.pdf#page=61",
          locator="Rapport intégré 2023, intensité de GES")
    event("divergence documentaire v3", canacol_row, "scope_2_emissions", 28.5, unit="tCO₂e",
          url="https://canacolenergy.com/site/assets/files/4145/canacol_energy_ltd_-18-10-2024-corporate-08-18-es.pdf#page=168",
          locator="Questionnaire CDP 2024, Q7.7", note="Le questionnaire classe 28,5 t en marché et 0 en localisation. L’inventaire ESG classe 28,5 t en localisation et la consommation multipliée par le facteur du réseau confirme l’ordre de grandeur.")
    apply_finance(canacol_row, {
        "currency": "USD", "fx_lcu_per_usd": 1, "source_url": canacol_filings + "#page=9",
        "locator": "Comptes consolidés audités 2023, bilan et résultat, pp. 2–3",
        "note": "Chiffre d’affaires total net des redevances. Périmètre du groupe distinct de l’inventaire gazier.",
        "revenue_native": 315803000, "net_income_native": 86237000, "total_assets_native": 1233428000,
        "assets_opening_native": 1014848000,
    })

    screened = patch("cdp")
    for p in screened:
        if p["status"] == "include":
            row = new_upstream_row(p)
            for label, url in p.get("supporting_urls", {}).items():
                event("contrôle de périmètre v3", row, "boundary_note", None, url=url, locator=label, note=p["note"])
            if p["company_name"] == "PetroReconcavo":
                petro_sustainability = "https://www.petroreconcavo.com.br/Download.aspx?Arquivo=fehlacjK2HASlwe7XSe9xg%3D%3D"
                put(row, "scope_3_coverage", "L’émetteur signale une absence de mesure systématisée du Scope 3.",
                    url=petro_sustainability + "#page=50", locator="Rapport de durabilité 2025, note de l’inventaire")
                for field, value in {"nox_tonnes": 15.44, "sox_tonnes": 6.31, "voc_tonnes": 1352.55, "particulate_matter_tonnes": 2.7}.items():
                    put(row, field, value, url=petro_sustainability + "#page=51",
                        locator="Rapport de durabilité 2025, tableau GRI 305-7, 2023 retraité, kg ÷ 1000", derived=True)
                apply_finance(row, {
                    "currency": "BRL", "fx_lcu_per_usd": 4.99437976287199,
                    "fx_source_url": "https://fred.stlouisfed.org/data/XRNCUSBRA618NRUG",
                    "source_url": "https://ri.petroreconcavo.com.br/Download.aspx?Arquivo=SLQSM2dB4cpk73FMqfHdQg%3D%3D",
                    "locator": "Comptes audités 2023, bilan et compte de résultat consolidés, colonnes Consolidado",
                    "note": "Ventes nettes et résultat consolidés. Montants publiés en milliers de BRL.",
                    "revenue_native": 2814361000, "net_income_native": 708938000, "total_assets_native": 6829184000,
                    "assets_opening_native": 6585094000,
                })
            if p["company_name"] == "Enauta":
                databook = "https://bravaenergia.com/wp-content/uploads/2024/05/Enauta-DatabookESG2023-EN.xlsx"
                put(row, "scope_3_emissions", 58918.52, url=databook, locator="Climate!F74, colonne 2023, émissions brutes")
                put(row, "scope_3_coverage", "Total brut publié. Catégories non ventilées. Émissions biogéniques de 12,7 tCO₂e déclarées séparément.",
                    url=databook, locator="Climate!F74:F75")
                for field, cell, value in (
                    ("carbon_monoxide_tonnes", "E108", 321.9), ("nox_tonnes", "E109", 1182.1),
                    ("sox_tonnes", "E110", 71.1), ("voc_tonnes", "E111", 89.8), ("particulate_matter_tonnes", "E113", 0),
                ):
                    put(row, field, value, url=databook, locator=f"Environmental!{cell}, colonne 2023, GRI 305-7")
                apply_finance(row, {
                    "currency": "BRL", "fx_lcu_per_usd": 4.99437976287199,
                    "fx_source_url": "https://fred.stlouisfed.org/data/XRNCUSBRA618NRUG",
                    "source_url": "https://publicidadelegal.valor.com.br/valor/2024/03/08/ENAUTA1574782108032024.pdf#page=1",
                    "locator": "Enauta Participações S.A., comptes audités 2023 en milliers de BRL, colonnes Consolidado",
                    "note": "Ventes nettes et perte nette du groupe. Les comptes couvrent un périmètre plus large que l’activité opérée.",
                    "revenue_native": 1388562000, "net_income_native": -45393000, "total_assets_native": 8137085000,
                    "assets_opening_native": 8276064000,
                })
            continue
        candidate = {"company_name": p["company_name"], "year": 2023, "company_id": None}
        for kind, field in (("production", "production_boe"), ("scope_1", "scope_1_emissions"), ("scope_2", "scope_2_emissions")):
            if p.get(f"{kind}_url"):
                event("contrôle CDP v3", candidate, field, p.get(field), url=p[f"{kind}_url"],
                      locator=p["locators"][kind], note=p["note"])

    panel = [r for r in original if r["source_group"] == "amont_2021_2024"]
    metric = "scope1_2_intensity_kgco2e_per_boe"

    for r in panel:
        updated = records[r["company_name"], r["year"]]
        assert all(r[f] == updated[f] for f in ("production_boe", "scope_1_emissions", "scope_2_emissions",
                                               metric, "cdp_climate_score", "cdp_assessment_year")), r["company_name"]
    for r in original:
        key = (r["company_name"], r["year"])
        for f in fields:
            if r[f] is not None and r[f] != records[key][f]:
                assert (key, f) in changes
    assert len(panel) == 64

    rows = sorted(records.values(), key=lambda r: (r["year"], r["company_name"].casefold()))
    assert len({(r["company_id"], r["year"]) for r in rows}) == len(rows)
    model["records"] = [[r[f] for f in fields] for r in rows]
    model["company_count"] = len({r["company_id"] for r in rows})
    dictionary["source_group"][3] = "Groupe d’origine. amont_2021_2024 pour le panel historique, amont_cdp_2023_extension pour les ajouts vérifiés de la comparaison 2023."
    for field, line in dictionary.items():
        line[-1] = sum(r[field] is not None for r in rows)
    with fichier_csv.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(fields)
        writer.writerows(map(value_text, r) for r in model["records"])
    return model
