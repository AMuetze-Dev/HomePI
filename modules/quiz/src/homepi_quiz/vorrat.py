"""Vorrat: kleine Bilder, vorab verschluesselt verteilt, mit der Frage entsperrt.

Rein - kein Netz, keine Datenbank. Rechnen ja: verkleinern und verschluesseln.

Das Problem: Ein Bild ist erst mit der Frage oeffentlich (es ist oft die
halbe Antwort). Wer dann erst Megabytes laden muss, sieht die Frage spaeter
als die anderen - und verliert beim Buzzer. Die Loesung: Jedes Handy holt
sich die Bilder der Runde schon vorher, klein und verschluesselt. Mit der
Frage kommt nur der Schluessel - sechzehn Byte, die durch jedes Netz gehen.

Je Frage und Teil (``bild``, ``option-0`` ...) ein eigener Schluessel, aus
einem Geheimnis der Runde abgeleitet: Das Hauptbild bleibt zu, wenn die
Leitung es verbirgt, auch wenn die Antwortbilder schon sichtbar sind.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import io
import uuid
import warnings
from collections import OrderedDict
from collections.abc import Hashable

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from PIL import Image, ImageOps

#: Laengste Kante der kleinen Fassung. Fuellt ein Handy in voller Breite,
#: ohne dass man Pixel sieht - und bleibt meist unter 100 kB.
KANTE = 960
#: WebP-Qualitaet. Bewusst mittelmaessig: Es geht ums schnelle Erkennen.
QUALITAET = 62
#: Groesser laedt das Quiz ohnehin nichts hoch (dienst.MAX_BILD_BYTES).
MAX_QUELLE = 3 * 1024 * 1024
#: Mehr Pixel entpackt der Pi nicht. Ein Foto mit 48 Megapixeln geht, eine
#: PNG-Bombe mit wenigen Kilobyte und 400 Megapixeln nicht.
MAX_PIXEL = 50_000_000


def kleinbild(inhalt: bytes) -> tuple[bytes, str] | None:
    """Die kleine Fassung eines Bildes, oder ``None``, wenn es keines ist.

    Ist sie nicht kleiner als das Original, bleibt es beim Original - ein
    winziges PNG als WebP neu zu kodieren, spart nichts.
    """
    if not inhalt or len(inhalt) > MAX_QUELLE:
        return None
    try:
        with warnings.catch_warnings():
            # Pillow warnt bei grossen Bildern nur; hier soll es abbrechen.
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(inhalt)) as quelle:
                original_mime = Image.MIME.get(quelle.format or "", "")
                breite, hoehe = quelle.size
                if breite * hoehe > MAX_PIXEL:
                    return None
                # JPEG gleich verkleinert dekodieren: ein Viertel der Arbeit.
                quelle.draft("RGB", (KANTE, KANTE))
                bild = ImageOps.exif_transpose(quelle)
                bild = bild.convert("RGBA" if _hat_transparenz(bild) else "RGB")
                bild.thumbnail((KANTE, KANTE), Image.Resampling.LANCZOS)
                puffer = io.BytesIO()
                bild.save(puffer, "WEBP", quality=QUALITAET, method=4)
    except (OSError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        return None
    klein = puffer.getvalue()
    if len(klein) >= len(inhalt) and original_mime:
        return inhalt, original_mime
    return klein, "image/webp"


#: EXIF-Ausrichtungen, bei denen Breite und Hoehe vertauscht gezeigt werden.
_GEKIPPT = frozenset({5, 6, 7, 8})


def bildmass(inhalt: bytes) -> tuple[int, int] | None:
    """Breite und Hoehe, wie der Browser das Bild zeigt. ``None``: kein Bild.

    Liest nur den Kopf der Datei - entpackt wird nichts.
    """
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(inhalt)) as bild:
                breite, hoehe = bild.size
                gekippt = bild.getexif().get(0x0112) in _GEKIPPT
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        return None
    if not breite or not hoehe:
        return None
    return (hoehe, breite) if gekippt else (breite, hoehe)


def _hat_transparenz(bild: Image.Image) -> bool:
    return bild.mode in ("RGBA", "LA", "PA") or "transparency" in bild.info


def schluessel(geheimnis: bytes, frage_id: uuid.UUID, teil: str) -> bytes:
    """128 Bit fuer AES-GCM, je Frage und Teil, immer derselbe."""
    return hmac.new(geheimnis, frage_id.bytes + teil.encode(), hashlib.sha256).digest()[:16]


def als_text(schluessel: bytes) -> str:
    """base64url ohne Auffuellung - so steht er im JSON und in keiner Adresse."""
    return base64.urlsafe_b64encode(schluessel).rstrip(b"=").decode()


def verschluesseln(schluessel: bytes, daten: bytes) -> bytes:
    """Nonce (12 Byte) und Geheimtext samt Pruefsumme - so liest es WebCrypto.

    Die Nonce haengt am Inhalt: gleicher Inhalt, gleiche Bytes, und der
    Browser darf die Datei aus seinem Zwischenspeicher nehmen. Zwei
    verschiedene Inhalte bekommen nie dieselbe Nonce.
    """
    nonce = hmac.new(schluessel, hashlib.sha256(daten).digest(), hashlib.sha256).digest()[:12]
    return nonce + AESGCM(schluessel).encrypt(nonce, daten, None)


def version(daten: bytes) -> str:
    """Kurzer Fingerabdruck fuer die Adresse: neues Bild, neue Adresse."""
    return hashlib.sha256(daten).hexdigest()[:12]


Eintrag = tuple[bytes, str] | None


class Zwischenspeicher:
    """Kleine Fassungen im Speicher, das zuletzt Benutzte bleibt.

    Zwanzig Handys holen dasselbe Bild - gerechnet wird es einmal. Auch
    ``None`` wird gemerkt: Ein kaputtes Bild wird nicht zwanzigmal entpackt.
    """

    def __init__(self, grenze: int) -> None:
        self._grenze = grenze
        self._belegt = 0
        self._eintraege: OrderedDict[Hashable, Eintrag] = OrderedDict()

    def kennt(self, kennung: Hashable) -> bool:
        return kennung in self._eintraege

    def holen(self, kennung: Hashable) -> Eintrag:
        if kennung not in self._eintraege:
            return None
        self._eintraege.move_to_end(kennung)
        return self._eintraege[kennung]

    def ablegen(self, kennung: Hashable, eintrag: Eintrag) -> None:
        groesse = len(eintrag[0]) if eintrag else 0
        if groesse > self._grenze:
            return
        if kennung in self._eintraege:
            self._entfernen(kennung)
        self._eintraege[kennung] = eintrag
        self._belegt += groesse
        while self._belegt > self._grenze:
            self._entfernen(next(iter(self._eintraege)))

    def _entfernen(self, kennung: Hashable) -> None:
        alt = self._eintraege.pop(kennung)
        self._belegt -= len(alt[0]) if alt else 0
