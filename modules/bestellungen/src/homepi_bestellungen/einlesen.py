"""Holt die Tabellenblaetter aus einer Excel-Datei. Was sie bedeuten, sagt
``dienst.deute``."""

from __future__ import annotations

import io
import zipfile

from openpyxl import load_workbook

from .dienst import Blatt, DateiUnbrauchbar, ist_leer

MAX_BYTES = 5 * 1024 * 1024
#: Eine xlsx ist ein ZIP. Ausgepackt darf sie nicht beliebig wachsen.
MAX_ENTPACKT = 60 * 1024 * 1024
MAX_BLAETTER = 100
MAX_ZEILEN = 2000
MAX_SPALTEN = 30

_KEIN_EXCEL = (
    "Das ist keine Excel-Datei, die sich lesen lässt. Sie muss auf .xlsx enden und darf "
    "kein Passwort haben. Eine alte .xls-Datei in Excel öffnen und als .xlsx speichern."
)


def blaetter_aus(daten: bytes) -> list[Blatt]:
    if len(daten) > MAX_BYTES:
        raise DateiUnbrauchbar(f"Die Datei ist zu groß (höchstens {MAX_BYTES // 1024 // 1024} MB).")
    try:
        with zipfile.ZipFile(io.BytesIO(daten)) as archiv:
            entpackt = sum(i.file_size for i in archiv.infolist())
    except zipfile.BadZipFile as fehler:
        raise DateiUnbrauchbar(_KEIN_EXCEL) from fehler
    if entpackt > MAX_ENTPACKT:
        raise DateiUnbrauchbar("Die Datei ist ausgepackt zu groß.")

    try:
        mappe = load_workbook(io.BytesIO(daten), read_only=True, data_only=True)
        blaetter: list[Blatt] = []
        for blatt in mappe.worksheets[:MAX_BLAETTER]:
            # Die Groessenangabe in der Datei ist nicht verlaesslich.
            blatt.reset_dimensions()
            zeilen = tuple(
                blatt.iter_rows(max_row=MAX_ZEILEN, max_col=MAX_SPALTEN, values_only=True)
            )
            blaetter.append(Blatt(name=blatt.title, zeilen=zeilen))
        mappe.close()
    except Exception as fehler:
        # openpyxl wirft je nach Schaden fast alles - fuer den Benutzer ist
        # es immer dasselbe: diese Datei geht nicht.
        raise DateiUnbrauchbar(_KEIN_EXCEL) from fehler

    gefuellt = [b for b in blaetter if not ist_leer(b)]
    if not gefuellt:
        raise DateiUnbrauchbar("Die Excel-Datei ist leer.")
    return gefuellt
