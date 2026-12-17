"""Zieht aus dem Bundeslebensmittelschluessel 4.0 die Werte, die das Modul braucht.

Einmalig von Hand, wenn das MRI eine neue Fassung herausgibt:

    uvx --from openpyxl python -I scripts/bls_umwandeln.py BLS_4_0_Daten_2025_DE.xlsx \
        src/homepi_vorkochen/daten/bls.csv.gz

Quelle: Max Rubner-Institut (2025): Bundeslebensmittelschluessel (BLS), Version 4.0 -
Deutsche Naehrstoffdatenbank. Karlsruhe. DOI: 10.25826/Data20251217-134202-0.
Kostenfrei und ohne Lizenzgebuehren nutzbar, auch in Software (BLS-FAQ, Frage 17).
"""

from __future__ import annotations

import csv
import gzip
import sys

import openpyxl

#: Spaltencode im BLS -> Spalte hier. Alles je 100 g essbarem Anteil.
SPALTEN = {
    "ENERCC": "kcal",
    "PROT625": "eiweiss",
    "FAT": "fett",
    "CHO": "kh",
    "FIBT": "ballaststoffe",
    "SUGAR": "zucker",
    "NACL": "salz",
}


def _zahl(wert: object) -> str:
    """Leer heisst unbekannt. "<LOD" liegt unter der Nachweisgrenze, also praktisch 0."""
    if wert is None or wert == "":
        return ""
    if isinstance(wert, str):
        if wert.strip().startswith("<"):
            return "0"
        try:
            wert = float(wert.replace(",", "."))
        except ValueError:
            return ""
    return f"{float(wert):.3f}".rstrip("0").rstrip(".")  # type: ignore[arg-type]


def main(quelle: str, ziel: str) -> None:
    blatt = openpyxl.load_workbook(quelle, read_only=True, data_only=True).worksheets[0]
    zeilen = blatt.iter_rows(values_only=True)
    kopf = [str(k or "") for k in next(zeilen)]
    stelle = {}
    for i, name in enumerate(kopf):
        code = name.split(" ", 1)[0]
        if code in SPALTEN and "[" in name:
            stelle[SPALTEN[code]] = i
    fehlt = set(SPALTEN.values()) - set(stelle)
    if fehlt:
        raise SystemExit(f"Spalten fehlen: {sorted(fehlt)}")
    anzahl = 0
    with gzip.open(ziel, "wt", encoding="utf-8", newline="") as datei:
        schreiber = csv.writer(datei)
        schreiber.writerow(["code", "name", *SPALTEN.values()])
        for zeile in zeilen:
            if not zeile[0]:
                continue
            werte = []
            for spalte in SPALTEN.values():
                werte.append(_zahl(zeile[stelle[spalte]]))
            schreiber.writerow([zeile[0], str(zeile[1]).strip(), *werte])
            anzahl += 1
    print(f"{anzahl} Lebensmittel nach {ziel}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
