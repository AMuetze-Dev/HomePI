"""Die Tabelle der eingetragenen Werte."""

from __future__ import annotations

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from ..modelle import Base, ZeitstempelMixin


class FremddienstWert(Base, ZeitstempelMixin):
    __tablename__ = "fremddienst_werte"

    #: Der Name der Umgebungsvariable, die er ersetzt.
    name: Mapped[str] = mapped_column(String(100), primary_key=True)
    #: Immer verschluesselt, auch Adressen - so muss niemand ueberlegen, was
    #: geheim genug ist.
    wert: Mapped[str] = mapped_column(Text, nullable=False)
    #: Der Name und kein Verweis: Er soll auch dann noch dastehen, wenn es das
    #: Konto nicht mehr gibt.
    geaendert_von: Mapped[str] = mapped_column(String(32), nullable=False)
