"""Aus gesprochenen Stuecken wird ein MP3. REIN: Bytes hinein, Bytes heraus."""

from __future__ import annotations

import io
import wave
from collections.abc import Sequence

import lameenc

from ..dienst import AufnahmeUngueltig

#: So liefert Gemini: 16 Bit, ein Kanal.
RATE = 24_000
#: Sprache klingt damit sauber, und zehn Minuten bleiben unter 5 MB.
KBIT = 64

#: Laenger liest niemand am Stueck. Aus dem Internet kommen hoechstens 70 MB
#: herein (middlewares.yml), das hier sind 58.
HOECHSTDAUER_MIN = 20
HOECHSTE_GROESSE = HOECHSTDAUER_MIN * 60 * RATE * 2 + 1_000

PAUSE_STUECK_MS = 1_000
PAUSE_ENDE_MS = 1_500


def rohdaten(ton: bytes) -> bytes:
    """Bestellt sind Rohdaten. Kommt trotzdem ein WAV, knackte sein Kopf am
    Anfang jedes Stuecks."""
    if ton[:4] != b"RIFF":
        return ton
    try:
        with wave.open(io.BytesIO(ton)) as datei:
            if (datei.getframerate(), datei.getnchannels(), datei.getsampwidth()) != (RATE, 1, 2):
                raise ValueError("unerwartetes Tonformat")
            return bytes(datei.readframes(datei.getnframes()))
    except (wave.Error, EOFError) as fehler:
        raise ValueError("unlesbares WAV") from fehler


def aufnahme(wav: bytes) -> bytes:
    """Was jemand eingelesen hat. Umgerechnet hat es schon der Browser."""
    if len(wav) > HOECHSTE_GROESSE:
        raise AufnahmeUngueltig(f"Höchstens {HOECHSTDAUER_MIN} Minuten passen.")
    try:
        pcm = rohdaten(wav) if wav[:4] == b"RIFF" else b""
    except ValueError:
        pcm = b""
    if not pcm:
        raise AufnahmeUngueltig("In der Aufnahme ist kein lesbarer Ton.")
    return pcm


def sekunden(pcm: bytes) -> float:
    return len(pcm) / 2 / RATE


def stille(ms: int) -> bytes:
    return b"\x00\x00" * (RATE * ms // 1000)


def setze_zusammen(stuecke: Sequence[bytes]) -> bytes:
    return stille(PAUSE_STUECK_MS).join(stuecke) + stille(PAUSE_ENDE_MS)


def als_mp3(pcm: bytes) -> bytes:
    kodierer = lameenc.Encoder()
    kodierer.set_bit_rate(KBIT)
    kodierer.set_in_sample_rate(RATE)
    kodierer.set_channels(1)
    kodierer.set_quality(2)
    kodierer.silence()
    return bytes(kodierer.encode(pcm) + kodierer.flush())
