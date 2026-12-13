"""Construit le schéma CSVW du jeu de données publié."""

import csv
import json
import re
from datetime import date
from pathlib import Path


CLE_PRIMAIRE = ("company_id", "year")
FORMATS = {
    "boolean": re.compile(r"true|false|1|0"),
    "date": re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}"),
    "decimal": re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)"),
    "integer": re.compile(r"[+-]?[0-9]+"),
}


def verifier_valeur(valeur, type_csvw):
    if type_csvw == "string" or valeur == "":
        return
    if FORMATS[type_csvw].fullmatch(valeur) is None:
        raise ValueError(f"valeur {valeur!r} incompatible avec le type {type_csvw}")
    if type_csvw == "date":
        date.fromisoformat(valeur)


def ecrire_schema(dataset_csv: Path, metadata_csv: Path) -> Path:
    """Vérifie les champs et écrit le schéma associé au fichier de données."""
    with metadata_csv.open(encoding="utf-8-sig", newline="") as fichier:
        champs = [ligne for ligne in csv.DictReader(fichier) if ligne["section"] == "field"]

    noms = [champ["key"] for champ in champs]
    if len(noms) != len(set(noms)) or not set(CLE_PRIMAIRE).issubset(noms):
        raise ValueError("Métadonnées de colonnes en double ou clé primaire absente.")

    colonnes = []
    for champ in champs:
        nom, type_csvw = champ["key"], champ["data_type"]
        if type_csvw not in FORMATS and type_csvw != "string":
            raise ValueError(f"Colonne {nom!r} de type CSVW inconnu {type_csvw!r}")
        description = champ["description"]
        if champ["unit"]:
            description += f" Unité de référence {champ['unit']}."
        colonne = {"name": nom, "datatype": type_csvw, "dc:description": description}
        if nom in CLE_PRIMAIRE:
            colonne["required"] = True
        colonnes.append(colonne)

    indice_entite, indice_annee = (noms.index(champ) for champ in CLE_PRIMAIRE)
    cles = set()
    with dataset_csv.open(encoding="utf-8-sig", newline="") as fichier:
        lecteur = csv.reader(fichier, strict=True)
        if next(lecteur, None) != noms:
            raise ValueError("Les champs du dictionnaire diffèrent de l’en-tête du CSV.")
        for ligne in lecteur:
            numero = lecteur.line_num
            if len(ligne) != len(colonnes):
                raise ValueError(f"Nombre de cellules incorrect à la ligne {numero}.")
            for colonne, valeur in zip(colonnes, ligne):
                try:
                    verifier_valeur(valeur, colonne["datatype"])
                except ValueError as erreur:
                    raise ValueError(f"Ligne {numero}, colonne {colonne['name']}. {erreur}") from erreur
            if not ligne[indice_entite] or not ligne[indice_annee]:
                raise ValueError(f"Clé primaire incomplète à la ligne {numero}.")
            cle = ligne[indice_entite], int(ligne[indice_annee])
            if cle in cles:
                raise ValueError(f"Clé primaire dupliquée à la ligne {numero}. {cle!r}")
            cles.add(cle)

    schema = {
        "@context": "http://www.w3.org/ns/csvw",
        "url": dataset_csv.name,
        "dc:title": "Durabilité et performance des entreprises, 2021–2025",
        "dc:description": "Les définitions, la provenance et les conditions de réutilisation sont documentées dans metadata.csv.",
        "dialect": {
            "encoding": "utf-8",
            "header": True,
            "delimiter": ",",
            "lineTerminators": ["\r\n"],
            "trim": False,
        },
        "tableSchema": {"null": "", "primaryKey": list(CLE_PRIMAIRE), "columns": colonnes},
    }
    destination = dataset_csv.with_name(f"{dataset_csv.name}-metadata.json")
    destination.write_text(json.dumps(schema, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    return destination
