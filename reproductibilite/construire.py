#!/usr/bin/env python3
"""Reconstruit les deux CSV livrés et leur schéma CSVW."""
import argparse
import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

from metadonnees import ecrire_metadonnees
from preparer import preparer
from schema import ecrire_schema


def verifier(fichier, attendue):
    empreinte = hashlib.sha256(fichier.read_bytes()).hexdigest()
    if empreinte != attendue:
        raise ValueError(f"L’empreinte SHA-256 de {fichier.name} diffère du manifeste.")


def construire(entrees, sortie):
    manifeste = json.loads((entrees / "manifest.json").read_text(encoding="utf-8"))
    for nom, somme in manifeste["entrees"].items():
        verifier(entrees / nom, somme)

    sortie.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=sortie, prefix=".calcul-") as dossier:
        intermediaire = Path(dossier)
        donnees = intermediaire / "dataset.csv"
        metadonnees = intermediaire / "metadata.csv"
        modele = preparer(entrees, donnees)
        ecrire_metadonnees(entrees, donnees, metadonnees, modele)
        ecrire_schema(donnees, metadonnees)
        for nom, somme in manifeste["sorties"].items():
            verifier(intermediaire / nom, somme)
        for nom, somme in manifeste["sorties"].items():
            destination = sortie / nom
            if destination.exists():
                verifier(destination, somme)
        for nom, somme in manifeste["sorties"].items():
            destination = sortie / nom
            if not destination.exists():
                shutil.move(intermediaire / nom, destination)
            print(f"{nom}  {somme}")

    print(f"{len(modele['records'])} observations, {modele['company_count']} entités.")
    print(f"Fichiers vérifiés dans {sortie.resolve()}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sortie", type=Path, default=Path("reproduction"),
                        help="dossier de destination des CSV et du schéma")
    args = parser.parse_args()
    try:
        construire(Path(__file__).resolve().parent / "entrees", args.sortie)
    except (OSError, ValueError, AssertionError, KeyError) as erreur:
        print(f"Construction interrompue. {erreur}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
