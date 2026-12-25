"""Vorrat: kleine Bilder, vorab verschluesselt geladen, mit der Frage entsperrt.

Wer schlechtes Netz hat, soll beim Zeigen nicht erst Megabytes laden. Das
Bild darf aber vorher nicht sichtbar sein - es ist oft die halbe Antwort.
Deshalb liegt es schon verschluesselt auf dem Handy; mit der Frage kommt
nur der Schluessel, ein paar Byte.
"""

from __future__ import annotations

import base64
import io
import uuid

import pytest
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from PIL import Image

from homepi_quiz import vorrat


def _bild(
    breite: int, hoehe: int, format: str = "PNG", modus: str = "RGB", **extra: object
) -> bytes:
    puffer = io.BytesIO()
    farbe: object = (200, 30, 30, 128) if modus == "RGBA" else (200, 30, 30)
    if modus == "P":
        Image.new("RGB", (breite, hoehe), (200, 30, 30)).convert("P").save(puffer, format, **extra)
    else:
        Image.new(modus, (breite, hoehe), farbe).save(puffer, format, **extra)  # type: ignore[arg-type]
    return puffer.getvalue()


def _groesse(inhalt: bytes) -> tuple[int, int]:
    with Image.open(io.BytesIO(inhalt)) as bild:
        return bild.size


class TestKleinbild:
    def test_grosses_foto_wird_klein_und_webp(self) -> None:
        gross = _bild(4000, 3000, "JPEG", quality=95)
        klein = vorrat.kleinbild(gross)
        assert klein is not None
        inhalt, mime = klein
        assert mime == "image/webp"
        assert max(_groesse(inhalt)) == vorrat.KANTE
        assert _groesse(inhalt) == (vorrat.KANTE, vorrat.KANTE * 3 // 4)
        assert len(inhalt) < len(gross)

    def test_hochformat_haelt_das_seitenverhaeltnis(self) -> None:
        inhalt, _ = vorrat.kleinbild(_bild(1500, 3000)) or (b"", "")
        assert _groesse(inhalt) == (vorrat.KANTE // 2, vorrat.KANTE)

    def test_kleines_bild_wird_nicht_vergroessert(self) -> None:
        inhalt, _ = vorrat.kleinbild(_bild(300, 200, "JPEG")) or (b"", "")
        assert _groesse(inhalt) == (300, 200)

    def test_wird_es_nicht_kleiner_bleibt_das_original(self) -> None:
        # Ein schon stark gepresstes JPEG wird als WebP nicht kleiner.
        puffer = io.BytesIO()
        Image.effect_noise((120, 80), 90).convert("RGB").save(puffer, "JPEG", quality=5)
        original = puffer.getvalue()
        assert vorrat.kleinbild(original) == (original, "image/jpeg")

    def test_transparenz_bleibt_erhalten(self) -> None:
        inhalt, _ = vorrat.kleinbild(_bild(2000, 2000, modus="RGBA")) or (b"", "")
        with Image.open(io.BytesIO(inhalt)) as bild:
            assert bild.mode == "RGBA"

    def test_palettenbild_und_gif_gehen_auch(self) -> None:
        assert vorrat.kleinbild(_bild(2000, 1000, "GIF", modus="P")) is not None
        assert vorrat.kleinbild(_bild(2000, 1000, "PNG", modus="P")) is not None

    def test_handyfoto_steht_richtig_herum(self) -> None:
        # Handys speichern quer und vermerken die Drehung nur in den EXIF-Daten.
        puffer = io.BytesIO()
        exif = Image.Exif()
        exif[0x0112] = 6  # 90 Grad im Uhrzeigersinn
        Image.new("RGB", (2000, 1000), (0, 0, 255)).save(puffer, "JPEG", exif=exif)
        inhalt, _ = vorrat.kleinbild(puffer.getvalue()) or (b"", "")
        assert _groesse(inhalt) == (vorrat.KANTE // 2, vorrat.KANTE)

    @pytest.mark.parametrize("kaputt", [b"", b"kein bild", b"\x89PNG\r\n\x1a\n" + b"\0" * 40])
    def test_kaputtes_bild_hat_keine_kleine_fassung(self, kaputt: bytes) -> None:
        assert vorrat.kleinbild(kaputt) is None

    def test_pixelbombe_wird_nicht_entpackt(self) -> None:
        # Wenige Kilobyte, aber hunderte Megapixel: der Pi soll daran nicht
        # seinen Speicher verlieren.
        puffer = io.BytesIO()
        Image.new("1", (20_000, 20_000)).save(puffer, "PNG")
        bombe = puffer.getvalue()
        assert len(bombe) < vorrat.MAX_QUELLE
        assert vorrat.kleinbild(bombe) is None


class TestSchluessel:
    GEHEIMNIS = b"g" * 32
    FRAGE = uuid.UUID(int=7)

    def test_je_frage_und_teil_ein_eigener(self) -> None:
        bild = vorrat.schluessel(self.GEHEIMNIS, self.FRAGE, "bild")
        assert len(bild) == 16
        assert bild != vorrat.schluessel(self.GEHEIMNIS, self.FRAGE, "option-0")
        assert bild != vorrat.schluessel(self.GEHEIMNIS, uuid.UUID(int=8), "bild")
        assert bild != vorrat.schluessel(b"h" * 32, self.FRAGE, "bild")

    def test_derselbe_schluessel_bei_jedem_aufruf(self) -> None:
        # Sonst passte nach einem Neustart des Gateways nichts mehr zum Vorrat.
        assert vorrat.schluessel(self.GEHEIMNIS, self.FRAGE, "bild") == vorrat.schluessel(
            self.GEHEIMNIS, self.FRAGE, "bild"
        )

    def test_als_text_fuer_den_browser(self) -> None:
        text = vorrat.als_text(b"\xff" * 16)
        assert "=" not in text and "+" not in text and "/" not in text
        assert base64.urlsafe_b64decode(text + "==") == b"\xff" * 16


class TestVerschluesseln:
    SCHLUESSEL = b"k" * 16

    def test_der_browser_kann_es_mit_aes_gcm_lesen(self) -> None:
        # Genau das tut WebCrypto: die ersten 12 Byte sind die Nonce.
        geheim = vorrat.verschluesseln(self.SCHLUESSEL, b"bilddaten")
        assert AESGCM(self.SCHLUESSEL).decrypt(geheim[:12], geheim[12:], None) == b"bilddaten"

    def test_ohne_schluessel_steht_nichts_lesbares_darin(self) -> None:
        assert b"bilddaten" not in vorrat.verschluesseln(self.SCHLUESSEL, b"bilddaten")

    def test_gleicher_inhalt_gleiche_bytes(self) -> None:
        # Damit der Browser die Datei aus seinem Zwischenspeicher nehmen darf.
        assert vorrat.verschluesseln(self.SCHLUESSEL, b"a") == vorrat.verschluesseln(
            self.SCHLUESSEL, b"a"
        )

    def test_anderer_inhalt_andere_nonce(self) -> None:
        # Dieselbe Nonce fuer zwei Inhalte waere bei GCM fatal.
        assert (
            vorrat.verschluesseln(self.SCHLUESSEL, b"a")[:12]
            != vorrat.verschluesseln(self.SCHLUESSEL, b"b")[:12]
        )

    def test_falscher_schluessel_scheitert(self) -> None:
        from cryptography.exceptions import InvalidTag

        geheim = vorrat.verschluesseln(self.SCHLUESSEL, b"bilddaten")
        with pytest.raises(InvalidTag):
            AESGCM(b"x" * 16).decrypt(geheim[:12], geheim[12:], None)


class TestBildmass:
    def test_breite_und_hoehe(self) -> None:
        assert vorrat.bildmass(_bild(1600, 900)) == (1600, 900)

    def test_gedrehtes_handyfoto_zaehlt_wie_gezeigt(self) -> None:
        # Der Browser dreht nach EXIF; die Klicks gehoeren zum gedrehten Bild.
        exif = Image.Exif()
        exif[0x0112] = 6
        assert vorrat.bildmass(_bild(1600, 900, "JPEG", exif=exif)) == (900, 1600)

    @pytest.mark.parametrize("kaputt", [b"", b"kein bild", b"\x89PNG\r\n\x1a\n" + b"\0" * 64])
    def test_kaputtes_hat_keines(self, kaputt: bytes) -> None:
        assert vorrat.bildmass(kaputt) is None


class TestZwischenspeicher:
    def test_merkt_sich_was_es_gerechnet_hat(self) -> None:
        speicher = vorrat.Zwischenspeicher(grenze=1000)
        speicher.ablegen(("a", 1), (b"x" * 10, "image/webp"))
        assert speicher.holen(("a", 1)) == (b"x" * 10, "image/webp")
        assert speicher.holen(("a", 2)) is None

    def test_wirft_das_aelteste_raus_wenn_voll(self) -> None:
        speicher = vorrat.Zwischenspeicher(grenze=25)
        speicher.ablegen("a", (b"x" * 10, "m"))
        speicher.ablegen("b", (b"x" * 10, "m"))
        speicher.holen("a")  # a ist frisch benutzt, b nicht
        speicher.ablegen("c", (b"x" * 10, "m"))
        assert speicher.holen("b") is None
        assert speicher.holen("a") is not None
        assert speicher.holen("c") is not None

    def test_zu_grosses_wird_gar_nicht_erst_abgelegt(self) -> None:
        speicher = vorrat.Zwischenspeicher(grenze=5)
        speicher.ablegen("a", (b"x" * 10, "m"))
        assert speicher.holen("a") is None

    def test_merkt_auch_dass_es_nichts_gab(self) -> None:
        # Ein kaputtes Bild soll nicht bei jedem Handy neu entpackt werden.
        speicher = vorrat.Zwischenspeicher(grenze=5)
        speicher.ablegen("a", None)
        assert speicher.kennt("a")
        assert speicher.holen("a") is None
        assert not speicher.kennt("b")
