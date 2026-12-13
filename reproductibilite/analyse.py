#!/usr/bin/env python3
"""Vérifie les deux CSV et recalcule les statistiques du rapport, avec Python 3.10+."""

import argparse
import csv
import hashlib
import json
import math
import re
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from statistics import mean, median, stdev

from rangs import SCORES, exact_p, spearman


INTENSITE = "scope1_2_intensity_kgco2e_per_boe"
SCOPES = ("scope_1_emissions", "scope_2_emissions")
PANEL = "amont_2021_2024"
SECTEUR = "oil and gas upstream operations"
DOSSIER_LIVRAISON = Path(__file__).resolve().parent.parent
EVENEMENTS = (
    "armed_conflict_event",
    "civil_unrest_event",
    "natural_disaster_event",
    "epidemic_event",
    "recession_event",
)
SANS_RESUME = {
    "wba_score_reported_100",
    "sustainability_score_other_reported_100",
    "fx_lcu_per_usd",
    "revenue_native",
    "net_income_native",
    "total_assets_native",
    "assets_opening_native",
}
REGLES_PAR_FAMILLE = (
    (("company_id", "company_name", "company_name_reported", "year", "country",
      "country_name", "sector", "sector_reported", "source_group"),
     "Vérifier l’identité, l’année et le classement dans la source avant de joindre la ligne."),
    (("revenue", "net_income", "total_assets", "assets_opening_usd", "revenue_native",
      "net_income_native", "total_assets_native", "assets_opening_native"),
     "Chercher le poste dans les comptes du même exercice et du même périmètre, en gardant la devise."),
    (("currency", "native_currency", "fx_lcu_per_usd"),
     "Vérifier la devise des comptes et le taux annuel documenté avant de convertir."),
    (("financial_period_start", "financial_period_end"),
     "Vérifier la date d’exercice dans les comptes. Utiliser uniquement l’année si la date exacte manque."),
    (("profit_margin_pct", "return_on_assets_pct", "emissions_intensity",
      "emissions_intensity_indicative_tco2e_per_musd", "scope_1_share_pct",
      "scope_2_share_pct", "scope_3_share_pct", "scope_1_share_reported_pct",
      "scope_2_share_reported_pct", "scope_3_share_reported_pct"),
     "Vérifier les composantes et le périmètre. Recalculer les ratios dérivés avec un dénominateur "
     "non nul. Pour une part publiée, rechercher la valeur d’origine."),
    (("scope_1_emissions", "scope_2_emissions", "scope_3_emissions", "scope_2_market_tco2e",
      "scope_2_unspecified_tco2e", "scope_1_2_reported_tco2e"),
     "Chercher la mesure dans l’inventaire du même périmètre. Garder la distinction entre zéro et absence."),
    (("scope_2_method", "scope_3_categories_reported", "scope_3_coverage", "indicative_scope_2_basis"),
     "Vérifier le détail dans la source et conserver une cellule vide si la méthode ou la couverture reste inconnue."),
    (("production_boe", INTENSITE, "brent_benchmark_usd_per_bbl", "upstream_revenue_brent_proxy_usd",
      "emissions_intensity_brent_proxy_tco2e_per_musd"),
     "Renseigner pour les producteurs de pétrole et de gaz. Vérifier la période, le périmètre et les "
     "composantes avant le calcul."),
    (("sustainability_score", "wba_act_score", "wba_act_core_grade", "wba_just_transition_score_100",
      "wba_score_reported_100", "sustainability_score_other_reported_100", "cdp_climate_score",
      "cdp_assessment_year", "rating_as_submitted"),
     "Chercher la note dans l’édition du fournisseur. Conserver l’année d’évaluation et l’échelle propres à la note."),
    ((*EVENEMENTS, "real_gdp_growth_pct"),
     "Chercher l’indicateur pour le pays du siège et l’année. Pour un événement, "
     "seule une absence documentée vaut zéro."),
    (("nox_tonnes", "sox_tonnes", "so2_tonnes", "voc_tonnes", "particulate_matter_tonnes",
      "carbon_monoxide_tonnes", "nmvoc_tonnes", "methane_tonnes"),
     "Consulter le tableau de rejets et vérifier la substance et l’unité. Garder vide si le rejet manque."),
)
CAS_PARTICULIERS = {
    "return_on_assets_pct": "Calculer seulement si le résultat et les actifs d’ouverture et de clôture "
    "couvrent le même périmètre. Les scissions peuvent empêcher le calcul.",
    "emissions_intensity": "Attendre des émissions de scopes 1 et 2 de localisation et un chiffre d’affaires "
    "observé de même période et périmètre.",
    "scope_2_emissions": "Chercher un Scope 2 par localisation. Une valeur de marché ou un tiret ne remplit pas ce champ.",
    "scope_3_emissions": "Chercher le total et les catégories couvertes. Un total partiel peut limiter la comparaison.",
    "scope_1_2_reported_tco2e": "Chercher un total explicitement publié. Un total seul ne permet pas de retrouver "
    "un scope absent.",
    "production_boe": "Chercher les volumes des mêmes actifs opérés et documenter la conversion en boe. "
    "Le champ est hors périmètre pour les autres secteurs.",
    "brent_benchmark_usd_per_bbl": "Chercher le prix spot annuel Brent de la même année pour les producteurs. "
    "Conserver distinct le chiffre d’affaires observé.",
    "cdp_climate_score": "Les notes CDP sont réservées à un usage autorisé et ne sont pas distribuées avec cette édition.",
    "cdp_assessment_year": "Les notes CDP sont réservées à un usage autorisé et ne sont pas distribuées avec cette édition.",
    "particulate_matter_tonnes": "Vérifier la taille des particules publiée et conserver le périmètre d’origine.",
    "so2_tonnes": "Chercher le SO₂ explicitement publié. Le total SOₓ peut l’inclure.",
    "matched_subset": "Vérifier le périmètre de collecte dans boundary_note et les références.",
}


def lire_csv(chemin):
    with chemin.open(encoding="utf-8-sig", newline="") as fichier:
        lecteur = csv.DictReader(fichier, strict=True)
        champs = lecteur.fieldnames
        if not champs or "" in champs or len(set(champs)) != len(champs):
            raise ValueError(f"{chemin} contient un en-tête vide ou en double.")
        lignes = []
        for ligne in lecteur:
            if None in ligne or None in ligne.values():
                raise ValueError(f"{chemin}, ligne {lecteur.line_num} de largeur incorrecte.")
            lignes.append(ligne)
        return champs, lignes


def choisir(lignes, champ, contexte):
    index = {}
    for ligne in lignes:
        valeur = ligne[champ]
        if not valeur or valeur in index:
            raise ValueError(f"{contexte}, valeur vide ou en double pour {champ} ({valeur!r}).")
        index[valeur] = ligne
    return index


def nombre(texte):
    valeur = float(texte)
    if not math.isfinite(valeur):
        raise ValueError(f"Nombre non fini ({texte!r}).")
    return valeur


def valider_type(texte, type_donnee):
    if type_donnee == "decimal":
        nombre(texte)
    elif type_donnee == "integer":
        if not re.fullmatch(r"[+-]?\d+", texte):
            raise ValueError("entier attendu")
    elif type_donnee == "boolean":
        if texte not in {"true", "false"}:
            raise ValueError("true ou false attendu")
    elif type_donnee == "date":
        if date.fromisoformat(texte).isoformat() != texte:
            raise ValueError("date AAAA-MM-JJ attendue")
    elif type_donnee != "string":
        raise ValueError(f"type inconnu ({type_donnee})")


def distribution(valeurs):
    return {
        "moyenne": mean(valeurs) if valeurs else None,
        "ecart_type": stdev(valeurs) if len(valeurs) >= 2 else None,
        "mediane": median(valeurs) if valeurs else None,
    }


def statistiques_champs(champs, lignes, dictionnaire):
    if champs != list(dictionnaire):
        raise ValueError("L’en-tête du jeu de données diffère du dictionnaire des métadonnées.")
    statistiques = {}
    for champ in champs:
        fiche = dictionnaire[champ]
        type_donnee = fiche["data_type"]
        presentes = [ligne[champ] for ligne in lignes if ligne[champ] != ""]
        for texte in presentes:
            try:
                valider_type(texte, type_donnee)
            except ValueError as erreur:
                raise ValueError(f"{champ}, valeur {texte!r} ({erreur}).") from erreur
        if (len(presentes) != int(fiche["records_present"])
                or len(lignes) != int(fiche["records_total"])):
            raise ValueError(f"La couverture de {champ} diffère des métadonnées.")
        unite = fiche["unit"]
        diviseur = 1
        if unite == "tCO₂e":
            unite, diviseur = "MtCO₂e", 1_000_000
        elif unite == "USD courants" or champ == "upstream_revenue_brent_proxy_usd":
            unite, diviseur = "GUSD courants", 1_000_000_000
        elif champ == "production_boe":
            unite, diviseur = "millions de boe", 1_000_000
        valeurs = []
        if type_donnee == "decimal" and champ not in SANS_RESUME:
            valeurs = [nombre(texte) / diviseur for texte in presentes]
        statistiques[champ] = {
            "type": type_donnee,
            "unite": unite,
            "renseignees": len(presentes),
            "vides": len(lignes) - len(presentes),
            **distribution(valeurs),
        }
    return statistiques


def ecrire_tableau(chemin, statistiques):
    regles = {champ: regle for champs, regle in REGLES_PAR_FAMILLE for champ in champs}
    regles.update(CAS_PARTICULIERS)
    regle_source = "Consulter la provenance et le document d’origine. Un blanc laisse le détail inconnu."
    colonnes = ("champ", "type", "unite", "n", "blancs", "moyenne", "ecart_type", "mediane",
                "traitement_si_vide")
    with chemin.open("w", encoding="utf-8", newline="") as fichier:
        ecrivain = csv.DictWriter(fichier, fieldnames=colonnes)
        ecrivain.writeheader()
        for champ, info in statistiques.items():
            ecrivain.writerow({
                "champ": champ,
                "type": info["type"],
                "unite": info["unite"],
                "n": info["renseignees"],
                "blancs": info["vides"],
                "moyenne": info["moyenne"],
                "ecart_type": info["ecart_type"],
                "mediane": info["mediane"],
                "traitement_si_vide": regles.get(champ, regle_source),
            })


def intensite(scope_1, scope_2, production):
    if production <= 0 or min(scope_1, scope_2) < 0:
        raise ValueError("Volumes positifs et émissions non négatives attendus.")
    return 1000 * (scope_1 + scope_2) / production


def controler(chemin, lignes, champs, registre, stats):
    empreinte = hashlib.sha256(chemin.read_bytes()).hexdigest()
    if empreinte != registre["sha256"]["value"]:
        raise ValueError("L’empreinte SHA-256 du jeu diffère de celle des métadonnées.")
    identifiants = registre["primary_key"]["value"].split(",")
    cles = [tuple(ligne[cle] for cle in identifiants) for ligne in lignes]
    if any(not all(cle) for cle in cles) or len(set(cles)) != len(lignes):
        raise ValueError("Clé entreprise-année vide ou en double.")
    couverture = {
        "observations": len(lignes),
        "companies": len({ligne["company_id"] for ligne in lignes}),
        "countries": len({ligne["country"] for ligne in lignes}),
        "fields": len(champs),
        "blank_cells": sum(info["vides"] for info in stats.values()),
    }
    for key, valeur in couverture.items():
        if valeur != int(registre[key]["value"]):
            raise ValueError(f"L’effectif {key} diffère des métadonnées.")
    mesures = {}
    for ligne in lignes:
        if ligne[INTENSITE]:
            cle = ligne["company_id"], ligne["year"]
            valeur = intensite(*(nombre(ligne[champ]) for champ in (*SCOPES, "production_boe")))
            if not math.isclose(valeur, nombre(ligne[INTENSITE]), rel_tol=1e-10, abs_tol=1e-10):
                raise ValueError(f"Intensité incohérente pour {ligne['company_name']} {ligne['year']}.")
            mesures[cle] = valeur
    return {
        "sha256": empreinte,
        **couverture,
        "cles_uniques": len(set(cles)),
        "observations_par_annee": dict(sorted(Counter(ligne["year"] for ligne in lignes).items())),
        "intensites_recalculees": len(mesures),
    }, mesures


def contexte_national(lignes):
    couples = defaultdict(dict)
    for ligne in lignes:
        cle = ligne["country"], ligne["year"]
        fiche = couples[cle]
        for champ in EVENEMENTS:
            valeur = ligne[champ]
            if valeur not in {"", "0", "1"}:
                raise ValueError(f"Valeur d’événement inattendue pour {cle} ({champ}).")
            if fiche.setdefault(champ, valeur) != valeur:
                raise ValueError(f"Valeurs d’événement contradictoires pour {cle} ({champ}).")
    effectifs = {}
    for champ in EVENEMENTS:
        compte = Counter(fiche[champ] for fiche in couples.values())
        effectifs[champ] = {"oui": compte["1"], "non": compte["0"], "vides": compte[""]}
    return {"pays_annees": len(couples), "evenements": effectifs}


def spearman_exact(notes, valeurs):
    if len(notes) != len(valeurs) or len(notes) < 2:
        raise ValueError("Le test de rang demande au moins deux observations appariées.")
    rho = spearman(notes, valeurs)
    if rho is None:
        raise ValueError("Le test de rang est indéfini pour une série constante.")
    permutation = exact_p(notes, valeurs)
    return {
        "entreprises": len(notes),
        "rho": rho,
        "p_unilaterale_negative": permutation["one_sided_p_negative"],
        "p_bilaterale": permutation["two_sided_p"],
        "permutations": permutation["unique_permutations"],
    }


def test_cdp(paires):
    notes, valeurs = zip(*paires)
    resultat = spearman_exact([SCORES[note] for note in notes], valeurs)
    resultat["effectif_par_note"] = dict(sorted(Counter(notes).items()))
    resultat["intensite_mediane"] = median(valeurs)
    return resultat


def intensites_moyennes(index_panel, mesures, fiches):
    annees_documentees = choisir(fiches, "company_id", "Années comparables")
    if set(annees_documentees) != set(index_panel):
        raise ValueError("Les années comparables doivent couvrir exactement le panel historique.")
    moyennes = {}
    for identifiant, fiche in annees_documentees.items():
        match = re.match(r"Années incluses \((\d{4}(?:, \d{4})*)\)", fiche["description"])
        if not match:
            raise ValueError(f"Liste d’années introuvable pour {fiche['company_name']}.")
        annees = match[1].split(", ")
        if len(set(annees)) != int(fiche["records_present"]):
            raise ValueError(f"Liste d’années incohérente pour {fiche['company_name']}.")
        moyenne = mean(mesures[identifiant, annee] for annee in annees)
        if not math.isclose(moyenne, nombre(fiche["value"]), rel_tol=1e-10, abs_tol=1e-10):
            raise ValueError(f"Moyenne des années comparables incohérente pour {fiche['company_name']}.")
        moyennes[identifiant] = {
            "entreprise": fiche["company_name"],
            "annees": [int(annee) for annee in annees],
            "intensite": moyenne,
        }
    return moyennes


def comparaisons_cdp(lignes, mesures, sections, tourmaline, notes_locales=None):
    lignes_2023 = [
        ligne for ligne in lignes
        if ligne["sector"] == SECTEUR
        and ligne["year"] == "2023" and ligne[INTENSITE]
        and (ligne["company_id"] in notes_locales if notes_locales is not None else
             ligne["cdp_assessment_year"] == "2024" and ligne["cdp_climate_score"])
    ]
    index_panel = choisir(
        (ligne for ligne in lignes_2023 if ligne["source_group"] == PANEL),
        "company_id",
        "Panel CDP 2023",
    )
    moyennes = intensites_moyennes(index_panel, mesures, sections["comparable_years"])
    paires = {
        ligne["company_id"]: (notes_locales[ligne["company_id"]] if notes_locales is not None else
                             ligne["cdp_climate_score"], mesures[ligne["company_id"], "2023"])
        for ligne in lignes_2023
    }
    resultats = {
        "cdp_2023_original": test_cdp([paires[identifiant] for identifiant in index_panel]),
        "cdp_2023_expanded": test_cdp(list(paires.values())),
        "cdp_comparable_average": test_cdp([
            (paires[identifiant][0], info["intensite"]) for identifiant, info in moyennes.items()
        ]),
        "cdp_without_petroreconcavo": test_cdp([
            paires[ligne["company_id"]] for ligne in lignes_2023
            if ligne["company_name"] != "PetroReconcavo"
        ]),
    }
    if tourmaline:
        fiches = choisir(
            (ligne for ligne in sections["provenance"]
             if ligne["company_name"] == "Tourmaline Oil" and ligne["year_start"] == "2023"),
            "key",
            "Provenance Tourmaline",
        )
        valeur = intensite(*(nombre(fiches[champ]["value"]) for champ in (*SCOPES, "production_boe")))
        resultats["cdp_with_tourmaline"] = test_cdp([
            *paires.values(), (notes_locales["tourmaline-oil"] if notes_locales is not None else
                              fiches["cdp_climate_score"]["value"], valeur)
        ])
    if notes_locales is not None:
        return resultats, moyennes
    attendus = choisir(sections["result"], "key", "Résultats de référence")
    for cle, resultat in resultats.items():
        fiche = attendus[cle]
        texte = f"ρ = {resultat['rho']:.3f}, p unilatérale = {resultat['p_unilaterale_negative']:.3f}"
        if texte != fiche["value"] or resultat["entreprises"] != int(fiche["records_present"]):
            raise ValueError(f"Le résultat {cle} diffère des métadonnées.")
    return resultats, moyennes


def comparaison_act(chemin):
    champs, lignes = lire_csv(chemin)
    if not {"company", "year", "wba_act_score", "intensity"} <= set(champs):
        raise ValueError("L’archive ACT doit contenir company, year, wba_act_score et intensity.")
    if any(ligne["year"] != "2023" for ligne in lignes):
        raise ValueError("Seule l’activité 2023 entre dans la comparaison ACT historique.")
    choisir(lignes, "company", "Archive ACT")
    resultat = spearman_exact(
        [nombre(ligne["wba_act_score"]) for ligne in lignes],
        [nombre(ligne["intensity"]) for ligne in lignes],
    )
    resultat["source"] = str(chemin)
    return resultat


def charger_notes_locales(chemin, lignes, tourmaline):
    champs, notes = lire_csv(chemin)
    requis = {"company_id", "cdp_assessment_year", "cdp_climate_score"}
    if not requis.issubset(champs):
        raise ValueError(f"Colonnes requises pour les notes locales. {', '.join(sorted(requis))}.")
    index = choisir(notes, "company_id", "Fichier de notes locales")
    attendus = {ligne["company_id"] for ligne in lignes
                if ligne["sector"] == SECTEUR and ligne["year"] == "2023" and ligne[INTENSITE]}
    if tourmaline:
        attendus.add("tourmaline-oil")
    if set(index) - attendus - {"tourmaline-oil"} or attendus - set(index):
        raise ValueError("Le fichier local doit couvrir exactement les producteurs de 2023 observés dans le jeu.")
    if any(note["cdp_assessment_year"] != "2024" or note["cdp_climate_score"] not in SCORES
           for note in index.values()):
        raise ValueError("Seules les notes valides de l’évaluation Climate Change 2024 sont attendues.")
    return {identifiant: note["cdp_climate_score"] for identifiant, note in index.items()}


def analyser(args):
    champs, lignes = lire_csv(args.dataset)
    _, meta = lire_csv(args.metadata)
    sections = defaultdict(list)
    for fiche in meta:
        sections[fiche["section"]].append(fiche)
    registre = choisir(sections["dataset"], "key", "Informations de version")
    dictionnaire = choisir(sections["field"], "key", "Dictionnaire")
    stats = statistiques_champs(champs, lignes, dictionnaire)
    controles, mesures = controler(args.dataset, lignes, champs, registre, stats)
    edition_sans_cdp = registre.get("edition", {}).get("value") == "sans_cdp"
    if args.notes_cdp and not edition_sans_cdp:
        raise ValueError("Le fichier de notes locales est destiné à l’édition sans notes CDP.")
    if edition_sans_cdp and not args.notes_cdp:
        index_panel = choisir(
            (ligne for ligne in lignes if ligne["source_group"] == PANEL and ligne["year"] == "2023"),
            "company_id", "Producteurs suivis",
        )
        moyennes = intensites_moyennes(index_panel, mesures, sections["comparable_years"])
        cdp = {
            "statut": "indisponible",
            "motif": "Cette édition ne contient pas les notes CDP nécessaires aux tests de rang.",
        }
    else:
        notes = charger_notes_locales(args.notes_cdp, lignes, args.tourmaline) if args.notes_cdp else None
        cdp, moyennes = comparaisons_cdp(lignes, mesures, sections, args.tourmaline, notes)
    resultat = {
        "integrite": controles,
        "statistiques_par_champ": stats,
        "contexte_national": contexte_national(lignes),
        "comparaisons_cdp": cdp,
        "moyennes_par_entreprise": moyennes,
    }
    if args.act:
        resultat["comparaison_act_historique"] = comparaison_act(args.act)
    return resultat


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Le code interne « amont » désigne les producteurs de pétrole et de gaz.",
    )
    parser.add_argument(
        "dataset", type=Path, nargs="?", default=DOSSIER_LIVRAISON / "dataset.csv",
        help="tableau à analyser (par défaut, dataset.csv livré avec le dossier reproductibilite)",
    )
    parser.add_argument(
        "metadata", type=Path, nargs="?", default=DOSSIER_LIVRAISON / "metadata.csv",
        help="dictionnaire et provenance (par défaut, metadata.csv livré avec le dossier reproductibilite)",
    )
    parser.add_argument("--notes-cdp", type=Path, help="fichier local de notes CDP utilisé avec autorisation")
    parser.add_argument("--tourmaline", action="store_true", help="ajouter la sensibilité Tourmaline")
    parser.add_argument("--act", type=Path, help="CSV historique de la comparaison ACT 2023")
    parser.add_argument("--sortie", type=Path, help="écrire le JSON dans ce fichier")
    parser.add_argument("--tableau", type=Path, help="exporter aussi les statistiques par champ en CSV")
    args = parser.parse_args()
    try:
        entrees = {chemin.resolve() for chemin in (args.dataset, args.metadata, args.act, args.notes_cdp) if chemin}
        sorties = [chemin.resolve() for chemin in (args.sortie, args.tableau) if chemin]
        if entrees.intersection(sorties) or len(set(sorties)) != len(sorties):
            raise ValueError("Les fichiers de sortie doivent différer des entrées et l’un de l’autre.")
        resultat = analyser(args)
        texte = json.dumps(resultat, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        if args.tableau:
            ecrire_tableau(args.tableau, resultat["statistiques_par_champ"])
        if args.sortie:
            args.sortie.write_text(texte, encoding="utf-8")
        else:
            sys.stdout.write(texte)
    except (csv.Error, KeyError, OSError, ValueError) as erreur:
        parser.exit(1, f"Erreur de vérification — {erreur}\n")


if __name__ == "__main__":
    main()
