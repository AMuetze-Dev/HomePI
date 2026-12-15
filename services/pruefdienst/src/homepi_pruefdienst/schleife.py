"""Der Ablauf: warten, einen Auftrag nehmen, ihn abarbeiten, melden.

Der Dienst hält nichts fest. Sein Gedächtnis ist der Auftrag im Artefakt —
stirbt der Container mitten im Lauf, steht dort, wie weit er kam, und der
nächste Start findet ihn wieder. Genau dafür ist ein Auftrag ein Datensatz
und kein Thread.
"""

from __future__ import annotations

import datetime as dt
import json
import logging
import time
from collections.abc import Callable
from typing import Any, cast

from . import dienst, druck, einsatzblatt, fallanlage, katalog, regeln
from .auskunft import GatewayAuskunft
from .einsatzbild import KeineAufstellung, Spielangabe, uebersicht_aus
from .gateway import Gateway, GatewayFehler
from .leser import BeispielLeser, Leser
from .regelwerk import lader
from .regelwerk.ordner import BUCH, regelordner

logger = logging.getLogger(__name__)


class Prueflauf:
    """Ein Durchgang durch die Aufträge und die Übertragungen."""

    def __init__(
        self,
        gateway: Gateway,
        leser: Leser,
        darf_schreiben: bool = False,
        drucken: Callable[[str], bytes] = druck.als_pdf,
    ) -> None:
        # Das eigene Konto: es sieht alle Auftraege und alle Uebertragungen.
        self._alle = gateway
        # Fuer wen gerade gearbeitet wird. Waehrend eines Auftrags das Gateway
        # dessen, der ihn angefordert hat -- siehe `Gateway.fuer`.
        self._gateway = gateway
        self._leser = leser
        self._darf_schreiben = darf_schreiben
        # HTML hinein, PDF heraus. In den Tests ohne Browser.
        self._drucken = drucken
        # Ob jemand zusieht. Steht in den Einstellungen und wird je Lauf neu
        # gelesen -- vor dem Anmelden ist es aus, denn ohne Seite gibt es auch
        # nichts zu fotografieren.
        self._zuschauen = False
        # Wie oft hoechstens ein Abbild hinausgeht, solange jemand zusieht.
        # Die Oberflaeche fragt alle zwei Sekunden nach; oefter waere eine
        # Leitung voller Bilder (~85 KiB je Stueck), die niemand sieht.
        self.vorschau_takt_s = 2.0
        self._letztes_abbild = float("-inf")
        # Ob Katalog und Vorlagen seit dem Start im Artefakt stehen. Siehe
        # `_abgleichen`.
        self._abgeglichen = False

    # ── Eine Runde ────────────────────────────────────────────────────────

    def runde(self) -> bool:
        """Einmal nachsehen. Gibt zurück, ob es etwas zu tun gab.

        Der Rückgabewert steuert nur, wie lange bis zum nächsten Mal gewartet
        wird — er ist kein Erfolg: ein gescheiterter Auftrag war auch Arbeit.
        """
        gearbeitet = False
        if not self._abgeglichen:
            self._abgleichen()

        auftrag = self._alle.offener_auftrag()
        if auftrag is not None:
            self._auftrag(auftrag)
            gearbeitet = True

        if self._uebertragungen():
            gearbeitet = True

        return gearbeitet

    # ── Ein Auftrag ───────────────────────────────────────────────────────

    def _auftrag(self, auftrag: dict[str, Any]) -> None:
        kennung = str(auftrag["id"])
        art = str(auftrag["art"])
        konto = str(auftrag.get("konto") or "")
        logger.info("Auftrag %s (%s) übernommen", kennung, art)

        try:
            if not konto:
                # Ohne das wuesste niemand, mit wessen Zugang -- und mit leerem
                # Konto saehe der Lauf die Staffeln aller.
                raise RuntimeError("Zu diesem Auftrag steht nicht, wer ihn angefordert hat")
            self._gateway = self._alle.fuer(konto)
            if art == "anmeldeprobe":
                self._anmeldeprobe(kennung)
            elif art == "fallprobe":
                self._fallprobe(kennung, str(auftrag.get("referenz") or ""))
            elif art == "staffeln":
                self._staffeln_holen(kennung)
            elif art == "initialisierung":
                self._initialisieren(kennung, auftrag.get("staffel_id"))
            elif art == "karten":
                self._karten_nachholen(kennung, auftrag.get("staffel_id"))
            elif art == "einsaetze":
                self._einsatzuebersicht(kennung, str(auftrag.get("referenz") or ""))
            else:
                self._pruefen(kennung, auftrag.get("staffel_id"))
        except Exception as fehler:
            # Jeder Fehler landet am Auftrag und nicht nur im Protokoll des
            # Containers: der Staffelleiter sieht sonst eine Anzeige, die
            # stehenbleibt, und weiß nicht, warum.
            logger.exception("Auftrag %s gescheitert", kennung)
            # Zuerst das Bild, dann die Meldung: beim Abschluss schliesst der
            # Leser seinen Browser, und danach gibt es nichts mehr zu
            # fotografieren. Genau dieses Bild beantwortet die Frage, an der
            # ohne Bildschirm niemand weiterkam -- woran es lag.
            self._zusehen(kennung, f"Gescheitert: {fehler}"[:200], art="fehler")
            self._melden_dass_gescheitert(kennung, fehler)
        finally:
            self._leser.schliessen()
            self._gateway = self._alle

    def _zusehen(self, kennung: str, schritt: str, art: str = "aktuell") -> None:
        """Ein Abbild der Seite ans Artefakt, fuer das Vorschaufenster.

        Nur wenn der Schalter "Beim Pruefen zusehen" an ist. Er hiess einmal
        "browser_sichtbar" und meinte ein echtes Fenster; im Container gibt es
        keinen Bildschirm, und auf Windows soll dieser Dienst nicht laufen
        muessen. Also wird die Seite fotografiert statt gezeigt.

        Fehler bleiben folgenlos. Ein Prueflauf, der am Zusehen scheitert,
        waere die schlechteste aller Hilfestellungen.
        """
        if not self._zuschauen:
            return
        self._letztes_abbild = time.monotonic()
        try:
            self._gateway.ansicht(kennung, art, self._leser.abbild(), schritt)
        except Exception:
            logger.warning("Das Zusehen ist gescheitert", exc_info=True)

    def _fortschritt(self, kennung: str | None, **felder: Any) -> None:
        """Fortschritt melden - und dabei, wenn jemand zusieht, die Seite zeigen.

        Am 03.12.2026 zeigte das Vorschaufenster den ganzen Lauf lang die
        Startseite nach der Anmeldung: ein Abbild ging nur an zwei, drei
        festen Stellen hinaus, beim Lesen der Berichte nie. Jeder gemeldete
        Schritt ist eine Stelle, an der sich die Seite geaendert haben kann -
        also geht dort eines hinaus, hoechstens alle `vorschau_takt_s`.
        """
        self._gateway.fortschritt(kennung, **felder)  # type: ignore[arg-type]
        if kennung is None or not self._zuschauen:
            return
        if time.monotonic() - self._letztes_abbild < self.vorschau_takt_s:
            return
        schritt = str(felder.get("schritt") or felder.get("zeile") or "")
        self._zusehen(kennung, schritt[:200])

    def _melden_dass_gescheitert(self, kennung: str, fehler: Exception) -> None:
        try:
            self._gateway.abschluss(kennung, "gescheitert", str(fehler)[:900])
        except GatewayFehler:
            # Wenn nicht einmal das Melden geht, ist das Artefakt weg. Dann
            # bleibt der Auftrag offen stehen, und der nächste Start sieht ihn.
            logger.exception("Der Abschluss von %s liess sich nicht melden", kennung)

    def _staffeln(self, staffel_id: object) -> list[dict[str, Any]]:
        """Die eine Staffel, oder alle aktiven."""
        alle = self._gateway.staffeln()
        if staffel_id:
            return [s for s in alle if str(s["id"]) == str(staffel_id)]
        return [s for s in alle if s.get("aktiv")]

    def _abgleichen(self) -> None:
        """Katalog und Vorlagen ins Artefakt, gleich nach dem Start.

        Bis zum 30.11.2026 geschah das nur im Prüflauf. Auf dem Pi waren
        Anmeldeprobe und Staffeln durch, einen Prüflauf gab es noch nicht --
        und unter "Regeln" stand nichts. Wer seinen Regelsatz einstellen will,
        bevor das erste Schreiben an einen Verein geht, braucht die Liste
        vorher.

        **Einmal je Start**, im Prüflauf dann wie bisher je Lauf. Scheitert
        es, wird es in der nächsten Runde wieder versucht: ein Gateway, das
        beim Start noch nicht steht, darf den Abgleich nicht bis zum nächsten
        Neustart verschieben. Arbeit im Sinne der Wartezeit ist es nicht.
        """
        try:
            self._regeln_spiegeln(None)
        except Exception:
            logger.exception("Die Regeldateien liessen sich beim Start nicht abgleichen")
        self._abgeglichen = self._katalog_melden(None) is not None
        if self._abgeglichen:
            logger.info("Regelkatalog und Vorlagen beim Start abgeglichen")

    def _zeile(self, kennung: str | None, zeile: str) -> None:
        """Eine Zeile ins Protokoll des Auftrags -- wenn es einen gibt."""
        if kennung is not None:
            self._fortschritt(kennung, zeile=zeile)

    def _vorlagen_anbieten(self, kennung: str | None) -> None:
        """Die mitgelieferten Regeldateien dem Artefakt anbieten.

        Die neun Pruefungen der Spielordnung lagen bisher nur hier im Ordner.
        Die Oberflaeche zeigte "Keine eigenen Regeldateien", obwohl neun
        liefen -- und zu bearbeiten gab es nichts.

        **Angeboten, nicht gesetzt.** Ob etwas davon angenommen wird,
        entscheidet das Artefakt: einmalig, und nie ueber etwas drueber. Der
        Vermerk liegt dort, weil dieser Ordner kein neues Abbild ueberlebt und
        eine Uebergabe, die sich nach jedem Neubau wiederholt, geloeschte
        Regeln zurueckholt.

        Ein Fehler kippt den Lauf nicht: die Vorlagen sind eine
        Bequemlichkeit, der Prueflauf die Arbeit. Aber er steht im Protokoll.
        """
        vorlagen = []
        for pfad in sorted(lader.VORLAGEN.glob("*.py")):
            try:
                vorlagen.append({"name": pfad.name, "inhalt": pfad.read_text(encoding="utf-8")})
            except OSError:
                logger.exception("Vorlage %s liess sich nicht lesen", pfad.name)
        if not vorlagen:
            return

        try:
            stand = self._gateway.vorlagen_uebergeben(vorlagen)
        except GatewayFehler:
            logger.exception("Die mitgelieferten Regeln liessen sich nicht uebergeben")
            self._zeile(
                kennung,
                "Die mitgelieferten Regeln ließen sich nicht übergeben — "
                "der Lauf nutzt die Dateien, die hier liegen",
            )
            return

        uebernommen = [str(n) for n in stand.get("uebernommen") or []]
        if uebernommen:
            logger.info("Mitgelieferte Regeln uebergeben: %s", ", ".join(uebernommen))
            self._zeile(
                kennung,
                f"{len(uebernommen)} mitgelieferte Regeln ins Artefakt übernommen "
                "— sie lassen sich jetzt dort bearbeiten",
            )

    def _regeln_spiegeln(self, kennung: str | None) -> None:
        """Die Regeldateien aus dem Artefakt in den eigenen Ordner schreiben.

        **Der Quelltext im Artefakt ist die Wahrheit, der Ordner die Kopie.**
        Vorher lagen die Pruefungen nur in einem Band am Dienst; wer sie
        aendern wollte, brauchte eine Konsole auf dem Pi.

        Geschrieben wird nur, was sich geaendert hat -- und entfernt, was im
        Artefakt nicht mehr steht oder dort abgeschaltet ist. Eine Datei, die
        im Ordner liegengeblieben ist, waere eine Regel, die laeuft, obwohl
        niemand sie mehr fuehrt.

        Die mitgelieferten Vorlagen bleiben unberuehrt: sie tragen keine
        Entsprechung im Artefakt, solange sie niemand hochgeladen hat, und sie
        hier wegzuraeumen hiesse, das Regelwerk beim ersten Lauf zu leeren.
        """
        self._vorlagen_anbieten(kennung)

        try:
            verzeichnis = self._gateway.regeldateien()
        except GatewayFehler:
            logger.exception("Die Regeldateien liessen sich nicht holen")
            # Nur hier zurueck: das Artefakt war nicht erreichbar, und dann
            # ist auch das Buch unten nicht zu beurteilen.
            return

        # **Kein frueher Ausstieg bei leerer Liste.** Wer seine letzte eigene
        # Regeldatei loescht, soll sie auch aus dem Ordner los sein -- mit
        # einem `return` an dieser Stelle laege die Kopie fuer immer da und
        # liefe bei jedem Lauf mit.
        ordner = regelordner()
        ordner.mkdir(parents=True, exist_ok=True)
        gefuehrt = {str(d.get("name") or "") for d in verzeichnis}
        geschrieben = 0

        for eintrag in verzeichnis:
            name = str(eintrag.get("name") or "")
            if not name:
                continue
            ziel = ordner / name
            if not eintrag.get("aktiv"):
                # Abgeschaltet heisst: liegt im Artefakt, laeuft hier nicht.
                ziel.unlink(missing_ok=True)
                continue
            try:
                inhalt = str(self._gateway.regeldatei(str(eintrag["id"])).get("inhalt") or "")
            except GatewayFehler:
                logger.exception("Regeldatei %s liess sich nicht holen", name)
                continue
            if ziel.exists() and ziel.read_text(encoding="utf-8") == inhalt:
                continue
            ziel.write_text(inhalt, encoding="utf-8")
            geschrieben += 1

        # Was das Artefakt einmal geschrieben hat und jetzt nicht mehr fuehrt,
        # muss weg -- sonst laeuft eine geloeschte Regel weiter.
        #
        # Welche das sind, steht in einem eigenen Verzeichnis im Ordner: ohne
        # das liesse sich eine geloeschte Datei nicht von einer der
        # mitgelieferten Vorlagen unterscheiden, und ein Aufraeumen leerte
        # beim ersten Lauf das ganze Regelwerk. Der Unterstrich haelt es vom
        # Lader fern.
        buch = ordner / BUCH
        try:
            vorher = set(json.loads(buch.read_text(encoding="utf-8"))) if buch.is_file() else set()
        except (OSError, ValueError):
            logger.warning("Das Verzeichnis der gespiegelten Regeln ist unlesbar")
            vorher = set()

        for name in sorted(vorher - gefuehrt):
            (ordner / name).unlink(missing_ok=True)
            logger.info("Regeldatei %s entfernt -- das Artefakt fuehrt sie nicht mehr", name)

        buch.write_text(json.dumps(sorted(gefuehrt), ensure_ascii=False), encoding="utf-8")

        if geschrieben:
            logger.info("%d Regeldatei(en) aus dem Artefakt geschrieben", geschrieben)
            self._zeile(kennung, f"{geschrieben} Regeldatei(en) aus dem Artefakt übernommen")

    def _katalog_melden(self, kennung: str | None) -> set[str] | None:
        """Was geprüft wird, dem Artefakt sagen -- und holen, was aus ist.

        Einmal beim Start (`_abgleichen`) und dann je Lauf: wer eine
        Regeldatei ändert, sieht die neue Regel im nächsten Lauf in der
        Übersicht, ohne etwas neu zu starten.

        Geht es schief, läuft der Prüflauf trotzdem. Die Übersicht ist dann
        veraltet; das ist ärgerlich, aber kein Grund, achtzig Spielberichte
        ungeprüft zu lassen.
        """
        try:
            gemeldet = regeln.katalog() + katalog.katalog()
            stand = self._gateway.regelkatalog_setzen(gemeldet)
        except Exception:
            logger.exception("Der Regelkatalog liess sich nicht melden")
            self._zeile(
                kennung, "Der Regelkatalog liess sich nicht melden -- geprüft wird trotzdem"
            )
            # `None` und nicht die leere Menge: der Abgleich beim Start muss
            # "gescheitert" von "nichts ist aus" unterscheiden.
            return None

        # Nur fuer den Fall, dass der Regelsatz gleich nicht zu lesen ist --
        # siehe `_regelsatz`.
        return {str(r["schluessel"]) for r in stand if not r.get("aktiv", True)}

    def _regelsatz(
        self, kennung: str, vorgabe: set[str]
    ) -> tuple[set[str], dict[str, dict[str, Any]]]:
        """Was aus ist, und welche Werte gelten -- beim Anforderer des Laufs.

        Geht es schief, wird mit den Vorgaben geprüft -- und das steht im
        Protokoll: wer eine Kulanz eingestellt hat und trotzdem eine
        Verspätung sieht, soll lesen können, warum.
        """
        try:
            satz = self._gateway.regelsatz()
        except Exception:
            logger.exception("Der Regelsatz liess sich nicht lesen")
            self._fortschritt(
                kennung,
                zeile="Der Regelsatz liess sich nicht lesen -- geprüft wird mit den Vorgaben",
            )
            return vorgabe, {}

        aus = {str(r) for r in satz.get("aus", [])}
        leiter = str(satz.get("staffelleiter") or "")
        wessen = f"Regelsatz von {leiter}" if leiter else "Eigener Regelsatz"
        # Nicht verschweigen: eine abgeschaltete Regel ist nicht dasselbe wie
        # eine, die nichts gefunden hat.
        zusatz = f", {len(aus)} Regel(n) abgeschaltet" if aus else ""
        self._fortschritt(kennung, zeile=f"{wessen}{zusatz}")
        return aus, dict(satz.get("werte") or {})

    def _mannschaften_von(self, staffel: dict[str, Any]) -> list[dict[str, Any]]:
        """Die Meldung dieser Staffel -- für § 68 die halbe Miete.

        Geht es schief, wird trotzdem geprüft: der Übersetzer erschließt die
        höheren Mannschaften dann aus den Namen. Schlechter als die gepflegte
        Liste, aber besser als gar keine Wartefristprüfung.
        """
        try:
            return list(self._gateway.mannschaften(str(staffel["id"])))
        except Exception:
            logger.exception("Die Mannschaften zu %s liessen sich nicht lesen", staffel["name"])
            return []

    def _pruefung_zu(
        self,
        zeile: dienst.Spielzeile,
        staffel: dict[str, Any],
        auskunft: GatewayAuskunft | None,
        abgeschaltet: set[str],
        werte: dict[str, dict[str, Any]],
        mannschaften: list[dict[str, Any]],
    ) -> tuple[list[dict[str, object]], list[dict[str, object]], str, dict[str, str]]:
        """Den Bericht holen, prüfen — und sagen, was er enthielt.

        Zurück kommen drei Dinge: die Befunde, die **Karten** und der
        Wettbewerb. Die Karten sind kein Befund; sie sind das Gedächtnis für
        § 58, und ohne sie meldet die Regel bei jeder gelben Karte, dass sie
        nicht zählen kann.

        Kommt kein Bericht, gibt es **eine Warnung und keine leere Liste**:
        ein Spiel ohne Befunde sieht in der Warteschlange aus wie eines, das
        geprüft und sauber war.
        """
        if isinstance(self._leser, BeispielLeser):
            return self._leser.befunde_zu(zeile), [], "Meisterschaft", {}

        if not zeile.gespielt:
            # Das Spiel läuft erst noch: es gibt keinen Bericht, und ihn zu
            # öffnen kostet eine Minute Warten auf eine Seite, die leer bleibt.
            # Am Spieltag ist das der Normalfall und keine Warnung.
            logger.info("Spiel %s ist noch nicht gespielt", zeile.dfbnet_id)
            return [], [], "", {}

        bericht = self._leser.bericht(zeile.dfbnet_id)
        if bericht is None:
            return regeln.nicht_gelesen("der Prüfdienst hat ihn nicht bekommen"), [], "", {}

        befunde = regeln.befunde_aus(bericht, abgeschaltet, werte) + katalog.befunde_aus(
            bericht,
            katalog.staffelangabe(staffel, mannschaften),
            auskunft=auskunft,
            abgeschaltet=abgeschaltet,
        )
        if not regeln.aufstellung_bekannt(bericht.home_squad):
            # Ohne Kader schweigen Spielrecht, Spielerfoto und Ordnungsdienst.
            # Ein Spiel, das nur deshalb sauber aussieht, ist die
            # gefährlichste Zeile in der Warteschlange.
            befunde += regeln.ohne_aufstellung()
        return (
            befunde,
            regeln.karten_aus(bericht),
            bericht.meta.competition,
            regeln.kopfdaten_aus(bericht),
        )

    def _anmelden(self, kennung: str) -> None:
        self._fortschritt(
            kennung, schritt="Melde mich bei DFBnet an", zeile="Hole die Zugangsdaten"
        )
        # Vor dem Anmelden, denn dabei entsteht der Browser: der Schalter aus
        # den Einstellungen gilt ab dem naechsten Lauf und nicht erst nach
        # einem Neustart des Dienstes.
        gewuenscht = bool(self._gateway.einstellungen().get("browser_sichtbar"))
        self._leser.sichtbar = gewuenscht
        # Derselbe Schalter steuert das Vorschaufenster: wer zusehen will,
        # bekommt Abbilder -- im Container ist das die einzige Art zuzusehen.
        self._zuschauen = gewuenscht

        benutzer, passwort = self._gateway.zugang()
        self._leser.anmelden(benutzer, passwort)

        # **Nach** dem Anmelden, denn erst dabei entsteht der Browser. Vorher
        # waere es eine Zusage, die der Lauf im Container nicht halten kann:
        # dort gibt es keinen Bildschirm, Chromium faellt auf unsichtbar
        # zurueck, und in der Oberflaeche stuende trotzdem "sichtbar".
        if gewuenscht:
            if getattr(self._leser, "sichtbar_misslungen", False):
                self._fortschritt(
                    kennung,
                    zeile=(
                        "Kein Fenster: der Dienst laeuft ohne Bildschirm (Container). "
                        "Es wird unsichtbar geprueft."
                    ),
                )
            else:
                self._fortschritt(kennung, zeile="Der Browser ist sichtbar")

        self._fortschritt(kennung, zeile=f"Angemeldet als {benutzer}")
        self._zusehen(kennung, "Angemeldet")

    def _anmeldeprobe(self, kennung: str) -> None:
        """Anmelden und sonst nichts.

        Der kuerzeste Auftrag von allen, und trotzdem ein eigener: ein
        falsches Passwort soll als falsches Passwort dastehen und nicht als
        "Staffeln liessen sich nicht holen". Fuer die Einrichtung ist das der
        Unterschied zwischen "noch einmal eintippen" und stundenlangem Suchen
        an der falschen Stelle.

        Er liest nichts und aendert nichts. Eine Probe, die nebenbei Daten
        anfasst, ist keine Probe -- und ein Verband sieht jeden Zugriff.
        """
        self._anmelden(kennung)
        self._fortschritt(kennung, schritt="Angemeldet", fortschritt=100, zeile="Der Zugang stimmt")
        self._zusehen(kennung, "Angemeldet")
        self._gateway.abschluss(kennung, "fertig", "Die Anmeldung bei DFBnet hat geklappt")

    def _fallprobe(self, kennung: str, vorgang_id: str) -> None:
        """Die Fallanlage proben: denselben Weg, und dann nicht speichern.

        **Ein Aktenzeichen ist dauerhaft.** Wer die Anlage ausprobieren will,
        legt sonst ein Verfahren gegen eine benannte Person an und loescht es
        nicht wieder. Deshalb geht dieser Auftrag bis vor das Speichern:
        Menue, Suche, Treffer, Formular, Felder.

        **Ohne die beiden Schalter.** Die huetten das Eintragen in DFBnet --
        eine Probe traegt nichts ein. Sie an ihnen haengen zu lassen hiesse:
        wer sie am dringendsten braucht, kommt nicht an sie heran.
        """
        if not vorgang_id:
            raise RuntimeError("Zu dieser Probe steht kein Vorgang")

        self._anmelden(kennung)
        self._fortschritt(
            kennung,
            schritt="Suche den Fall",
            fortschritt=40,
            zeile="Es wird nichts angelegt — nur nachgesehen, ob alles passt",
        )

        anlage = self._anlage_fuer(vorgang_id)
        ergebnis = self._leser.fall_anlegen(anlage, trockenlauf=True)
        self._zusehen(kennung, "Formular geprüft")
        if not ergebnis.erfolg:
            raise RuntimeError(ergebnis.meldung)
        self._gateway.abschluss(kennung, "fertig", ergebnis.meldung)

    def _einsatzuebersicht(self, kennung: str, referenz: str) -> None:
        """Ein Blatt mit den Einsaetzen einer Mannschaft, zu einem Spiel.

        `referenz`: "<Spiel>:heim" oder "<Spiel>:gast". Gelesen wird nur der
        Bericht und die Einsatzstatistik; eingetragen wird nichts.
        """
        spiel_id, _, seite = referenz.partition(":")
        if not spiel_id or seite not in ("heim", "gast"):
            raise RuntimeError("Zu dieser Übersicht steht nicht, um welche Mannschaft es geht")

        spiel = self._gateway.spiel(spiel_id)
        staffel = next(
            (s for s in self._gateway.staffeln() if str(s["id"]) == str(spiel.get("staffel_id"))),
            None,
        )
        if staffel is None:
            raise RuntimeError("Zu diesem Spiel gibt es keine Staffel mehr")
        mannschaft = str(spiel[seite])
        hoehere = next(
            (
                [str(h) for h in m.get("hoehere") or []]
                for m in self._mannschaften_von(staffel)
                if str(m.get("name") or "") == mannschaft
            ),
            [],
        )

        self._anmelden(kennung)
        self._fortschritt(
            kennung,
            schritt="Suche den Spielbericht",
            fortschritt=15,
            zeile=f"Einsatzübersicht {mannschaft}",
        )
        if not self._trefferliste_fuer(spiel):
            raise RuntimeError("Das Spiel steht an seinem Spieltag nicht in DFBnet")

        def melde(nummer: int, gesamt: int) -> None:
            self._fortschritt(
                kennung,
                schritt=f"Lese die Einsätze: {nummer} von {gesamt} Spielern",
                fortschritt=20 + 65 * nummer // max(gesamt, 1),
            )

        kader = self._leser.einsaetze(str(spiel["dfbnet_id"]), mannschaft, seite == "heim", melde)
        if kader is None:
            raise RuntimeError("Der Spielbericht ließ sich nicht öffnen")
        if not kader.spieler:
            raise KeineAufstellung(f"Im Spielbericht steht noch keine Aufstellung von {mannschaft}")
        ohne = sum(1 for k in kader.spieler if kader.statistik.get(k) is None)
        if ohne == len(kader.spieler):
            raise RuntimeError("DFBnet hat zu keinem Spieler Einsatzdaten geliefert")

        self._fortschritt(kennung, schritt="Erstelle das PDF", fortschritt=90)
        blatt = uebersicht_aus(
            Spielangabe(
                heim=str(spiel["heim"]),
                gast=str(spiel["gast"]),
                datum=dt.date.fromisoformat(str(spiel["datum"])),
                anstoss=str(spiel.get("anstoss") or ""),
                spieltag=str(spiel.get("spieltag") or ""),
                spielnummer=str(spiel.get("spielnummer") or ""),
                ergebnis=str(spiel.get("ergebnis") or ""),
                staffel=str(staffel.get("name") or ""),
                saison=str(staffel.get("saison") or ""),
                spieltage=int(staffel.get("spieltage") or 0),
            ),
            mannschaft,
            hoehere,
            kader.lineup,
            kader.statistik,
        )
        # Zuerst DFBnet zu: zwei Playwright in einem Faden vertragen sich nicht.
        self._leser.schliessen()
        pdf = self._drucken(einsatzblatt.als_html(blatt))
        self._gateway.einsatzuebersicht_ablegen(spiel_id, seite, pdf)

        meldung = f"Einsatzübersicht {mannschaft} erstellt"
        if ohne:
            meldung += f" — zu {ohne} Spieler(n) kamen keine Einsatzdaten"
        self._gateway.abschluss(kennung, "fertig", meldung)

    def _anlage_fuer(self, vorgang_id: str) -> fallanlage.Anlage:
        """Die Angaben eines Falls, jede aus der Quelle, in der sie lebt.

        Gemeinsam fuer Probe und Anlage: zwei Stellen, die denselben Fall
        zusammensetzen, setzen ihn irgendwann verschieden zusammen -- und dann
        prueft die Probe etwas anderes als das, was spaeter hinausgeht.
        """
        vorgang = self._gateway.vorgang(vorgang_id)
        spiel = self._gateway.spiel(str(vorgang.get("spiel_id") or ""))
        staffeln = {str(s["id"]): s for s in self._gateway.staffeln()}
        staffel = staffeln.get(str(spiel.get("staffel_id")))
        if staffel is None:
            raise RuntimeError("Zu diesem Spiel gibt es keine Staffel mehr")
        return fallanlage.Anlage(
            spielkennung=str(spiel.get("spielnummer") or ""),
            saison=str(staffel.get("saison") or ""),
            gericht=str(staffel.get("sportgericht") or ""),
            tatbestand=str(vorgang.get("grund") or ""),
        )

    def _staffeln_holen(self, kennung: str) -> None:
        """Die eigenen Staffeln aus DFBnet uebernehmen.

        Der kuerzeste Auftrag von allen: anmelden, eine Liste lesen,
        einspielen. Er ersetzt das Abschreiben von Hand -- und genau daran war
        die Pruefung gescheitert, mit einer Spielklasse, die DFBnet nicht
        kennt.

        Eine leere Liste ist **kein** Erfolg. Sie hiesse, das Konto fuehre
        keine Staffeln, und das naechste Einspielen loeschte nichts, aber der
        Staffelleiter stuende vor einer Anzeige, die nichts sagt.
        """
        self._anmelden(kennung)
        verband = str(self._gateway.einstellungen().get("verband") or "")

        # Die Saison aus einer vorhandenen Staffel, sonst keine: ohne Angabe
        # bleibt DFBnets eigene Vorauswahl stehen, und die steht auf der
        # laufenden. Eine geratene Jahreszahl waere schlechter als keine.
        saison = next(
            (str(s.get("saison") or "") for s in self._gateway.staffeln() if s.get("saison")), ""
        )

        self._fortschritt(
            kennung, schritt="Hole die eigenen Staffeln", fortschritt=40, zeile="Suche in DFBnet"
        )
        gefunden = self._leser.eigene_staffeln(saison, verband)
        if not gefunden:
            raise RuntimeError(
                "DFBnet hat unter 'Eigene Staffeln' keine einzige geliefert. "
                "Sieht dieses Konto wirklich eigene Staffeln, und stimmt die "
                "Saison?"
            )

        self._fortschritt(
            kennung,
            fortschritt=80,
            zeile="Gefunden: " + ", ".join(str(s.get("name") or "?") for s in gefunden),
        )
        antwort = self._gateway.staffeln_aus_dfbnet(gefunden)
        angelegt = int(antwort.get("angelegt") or 0)
        aktualisiert = int(antwort.get("aktualisiert") or 0)
        self._gateway.abschluss(
            kennung,
            "fertig",
            f"{angelegt} angelegt, {aktualisiert} aufgefrischt",
        )

    def _pruefen(self, kennung: str, staffel_id: object) -> None:
        staffeln = self._staffeln(staffel_id)
        if not staffeln:
            self._ohne_staffel(kennung, "prüfen")
            return

        self._anmelden(kennung)

        werte = self._gateway.einstellungen()
        von, bis = dienst.zeitraum(dt.date.today(), int(werte["pruefzeitraum_tage"]))
        self._fortschritt(
            kennung,
            zeile=f"Zeitraum {dienst.als_dfbnet_datum(von)} bis {dienst.als_dfbnet_datum(bis)}",
        )

        # Der Verwarnungszaehler nach Paragraf 58. Einer je Lauf, damit die
        # Karten einer Person einmal geholt werden und nicht je Spiel neu.
        auskunft = GatewayAuskunft(self._gateway, regeln.saisonbeginn(bis.strftime("%d.%m.%Y")))
        # Erst spiegeln, dann melden: der Katalog entsteht aus den Dateien
        # im Ordner, und eine frisch hochgeladene Regel soll schon in diesem
        # Lauf zaehlen.
        self._regeln_spiegeln(kennung)
        vorgabe_aus = self._katalog_melden(kennung) or set()
        abgeschaltet, regelwerte = self._regelsatz(kennung, vorgabe_aus)

        gepruefte = befunde = 0
        nicht_geprueft: list[str] = []
        for i, staffel in enumerate(staffeln):
            name = str(staffel["name"])
            self._fortschritt(
                kennung,
                schritt=f"Lese {name}",
                fortschritt=dienst.fortschritt(i, len(staffeln)),
            )

            try:
                zeilen = self._leser.spiele(dienst.kennung_aus(staffel), von, bis)
            except dienst.StaffelNichtGefunden as fehler:
                # Nicht weiterwerfen: die anderen Staffeln sollen laufen. Aber
                # auch nicht verschweigen -- diese hier ist ungeprueft, und das
                # sieht sonst aus wie "keine Spiele im Zeitraum".
                nicht_geprueft.append(name)
                self._fortschritt(kennung, zeile=f"{name}: {fehler}")
                logger.error("Staffel %s wurde nicht geprueft: %s", name, fehler)
                # Die Suchmaske steht noch, samt dem, was in den Auswahlfeldern
                # stand. Genau dieses Bild beantwortet die Frage, woran es lag:
                # welche Spielklasse DFBnet anbot und welche gesucht wurde.
                self._zusehen(kennung, f"{name} nicht gefunden"[:200], art="fehler")
                continue

            # Erst jetzt, nicht vor dem Abruf: vorher stuende auf dem Bild noch
            # die Seite der vorigen Staffel -- unter dem Namen der naechsten.
            self._zusehen(kennung, f"Trefferliste {name}"[:200])

            # Was der Staffelleiter schon freigegeben hat, wird nicht noch
            # einmal gelesen: "Prueferfreigabe" ist der Stand, den **seine**
            # Freigabe setzt. Ein Bericht in diesem Stand ist bearbeitet, und
            # ihn erneut einzuspielen setzte abgehakte Spiele zurueck in die
            # Warteschlange.
            #
            # Nur dieser eine Stand. "Schiedsrichterfreigabe" und "In
            # Nacherfassung" warten noch auf ihn, und ein **leerer** Stand
            # heisst *nicht bekannt* -- der wird geprueft, nicht uebersprungen.
            bearbeitet = [z for z in zeilen if dienst.schon_bearbeitet(z.status)]
            if bearbeitet:
                zeilen = [z for z in zeilen if not dienst.schon_bearbeitet(z.status)]
                self._fortschritt(
                    kennung,
                    zeile=(
                        f"{name}: {len(bearbeitet)} Bericht(e) mit Prüferfreigabe "
                        "übersprungen — die sind schon bearbeitet"
                    ),
                )

            self._unbekannte_nachlesen(kennung, staffel, bearbeitet)

            mannschaften = self._mannschaften_von(staffel)

            if zeilen:
                self._fortschritt(
                    kennung, zeile=f"{name}: {len(zeilen)} Spielbericht(e) im Zeitraum"
                )

            ausbeute = dienst.Ausbeute()
            for nummer, zeile in enumerate(zeilen):
                gefunden, karten, wettbewerb, kopfdaten = self._pruefung_zu(
                    zeile, staffel, auskunft, abgeschaltet, regelwerte, mannschaften
                )
                ausbeute.aufnehmen(zeile, gefunden, karten, wettbewerb, kopfdaten)
                # Je Bericht eine Meldung: ein Lauf ueber achtzig Berichte
                # dauert eine Viertelstunde, und ein Balken, der dabei steht,
                # sieht aus wie ein Dienst, der haengt.
                self._fortschritt(
                    kennung,
                    fortschritt=dienst.fortschritt_im_schritt(
                        i, len(staffeln), nummer + 1, len(zeilen)
                    ),
                    zeile=(
                        f"{nummer + 1}/{len(zeilen)} "
                        f"{'gelesen' if zeile.gespielt else 'noch nicht gespielt'}: "
                        f"{zeile.heim} gegen {zeile.gast}"
                    ),
                )

            if ausbeute.uebersprungen:
                self._fortschritt(
                    kennung,
                    zeile=f"{name}: {ausbeute.uebersprungen} Zeile(n) ohne Datum übersprungen",
                )

            if ausbeute.spiele:
                ergebnis = self._gateway.einspielen(str(staffel["id"]), ausbeute.spiele)
                gepruefte += len(ausbeute.spiele)
                befunde += ausbeute.befunde
                self._fortschritt(
                    kennung,
                    gepruefte=gepruefte,
                    befunde=befunde,
                    zeile=(
                        f"{name}: {ergebnis['angelegt']} neu, "
                        f"{ergebnis['aktualisiert']} aufgefrischt, "
                        f"{ausbeute.befunde} Befunde"
                    ),
                )
            else:
                self._fortschritt(kennung, zeile=f"{name}: nichts im Zeitraum")

        if nicht_geprueft:
            # Nicht "fertig": der Lauf hat nicht getan, wofuer er angefordert
            # wurde. Ein gruener Haken ueber einer halben Pruefung ist die
            # gefaehrlichste Auskunft, die diese Anzeige geben kann.
            self._gateway.abschluss(
                kennung,
                "gescheitert",
                "Nicht geprüft, weil DFBnet sie nicht angeboten hat: " + ", ".join(nicht_geprueft),
            )
            return

        self._gateway.abschluss(kennung, "fertig")

    # ── Karten nachholen ──────────────────────────────────────────────────
    #
    # Gewuenscht am 30.11.2026: wer mitten in der Saison umsteigt oder einen
    # Tag Ausfall hatte, verlor die Karten davor -- und mit ihnen den Nutzen
    # des Verwarnungszaehlers nach Paragraf 58.

    def _karten_lesen(
        self, kennung: str, name: str, zeilen: list[dienst.Spielzeile]
    ) -> tuple[list[dict[str, object]], int]:
        """Aus jedem gespielten Bericht nur die Karten. (Spiele, nicht bekommen)

        **Ohne die Einsatzabfragen je Spieler**: fuer Karten braucht es die
        Aufstellung (die Passnummern), aber nicht die dreissig Abfragen der
        Saisoneinsaetze -- sie sind der langsamste Teil eines Berichts.
        """
        gespielt = [z for z in zeilen if z.gespielt and z.brauchbar]
        spiele: list[dict[str, object]] = []
        nicht_bekommen = 0
        vorher = self._leser.mit_einsaetzen
        self._leser.mit_einsaetzen = False
        try:
            for nummer, zeile in enumerate(gespielt):
                bericht = self._leser.bericht(zeile.dfbnet_id)
                if bericht is None:
                    nicht_bekommen += 1
                    continue
                assert zeile.datum is not None
                karten = regeln.karten_aus(bericht)
                spiele.append(
                    {
                        "dfbnet_id": zeile.dfbnet_id,
                        "datum": zeile.datum.isoformat(),
                        "heim": zeile.heim,
                        "gast": zeile.gast,
                        "ergebnis": zeile.ergebnis,
                        "karten": karten,
                        "wettbewerb": bericht.meta.competition,
                        **regeln.kopfdaten_aus(bericht),
                        "freigegeben": dienst.schon_bearbeitet(zeile.status),
                        "befunde": [],
                    }
                )
                self._fortschritt(
                    kennung,
                    zeile=(
                        f"{name} {nummer + 1}/{len(gespielt)}: {zeile.heim} gegen "
                        f"{zeile.gast}, {len(karten)} Karte(n)"
                    ),
                )
        finally:
            self._leser.mit_einsaetzen = vorher
        return spiele, nicht_bekommen

    def _unbekannte_nachlesen(
        self, kennung: str, staffel: dict[str, Any], bearbeitet: list[dienst.Spielzeile]
    ) -> None:
        """Freigegebene Spiele, die StaffelPilot nie gelesen hat: ihre Karten.

        Der Prueflauf ueberspringt, was in DFBnet schon freigegeben ist. Kannte
        StaffelPilot ein solches Spiel nicht -- ein Tag Ausfall, oder von Hand
        in DFBnet freigegeben --, fehlten seine Karten fuer immer.
        """
        if not bearbeitet:
            return
        try:
            bekannt = set(self._gateway.spielkennungen(str(staffel["id"])))
        except GatewayFehler:
            logger.exception("Die bekannten Spiele liessen sich nicht holen")
            return
        unbekannt = [z for z in bearbeitet if z.dfbnet_id not in bekannt]
        if not unbekannt:
            return
        name = str(staffel["name"])
        spiele, _ = self._karten_lesen(kennung, name, unbekannt)
        if spiele:
            self._gateway.einspielen(str(staffel["id"]), spiele, nur_karten=True)
            self._fortschritt(
                kennung,
                zeile=(
                    f"{name}: {len(spiele)} freigegebene(s) Spiel(e) kannte StaffelPilot "
                    "noch nicht — Karten nachgeholt"
                ),
            )

    def _karten_nachholen(self, kennung: str, staffel_id: object) -> None:
        """Die Karten der ganzen Saison, auch aus freigegebenen Berichten.

        Keine Befunde, kein Haken: das Artefakt ersetzt nur die Karten je Spiel
        (`nur_karten`). Ein zweiter Lauf verdoppelt deshalb nichts.
        """
        staffeln = self._staffeln(staffel_id)
        if not staffeln:
            self._ohne_staffel(kennung, "Karten nachholen")
            return

        self._anmelden(kennung)
        heute = dt.date.today()
        von = dt.date(heute.year if heute.month >= 7 else heute.year - 1, 7, 1)
        self._fortschritt(
            kennung,
            zeile=(
                f"Karten nachholen: {dienst.als_dfbnet_datum(von)} bis "
                f"{dienst.als_dfbnet_datum(heute)}"
            ),
        )

        nicht_gelesen: list[str] = []
        for i, staffel in enumerate(staffeln):
            name = str(staffel["name"])
            self._fortschritt(
                kennung,
                schritt=f"Karten aus {name}",
                fortschritt=dienst.fortschritt(i, len(staffeln)),
            )
            try:
                zeilen = self._leser.spiele(dienst.kennung_aus(staffel), von, heute)
            except dienst.StaffelNichtGefunden as fehler:
                nicht_gelesen.append(name)
                self._fortschritt(kennung, zeile=f"{name}: {fehler}")
                continue

            spiele, nicht_bekommen = self._karten_lesen(kennung, name, zeilen)
            if spiele:
                self._gateway.einspielen(str(staffel["id"]), spiele, nur_karten=True)
            karten = sum(len(cast(list[object], s["karten"])) for s in spiele)
            zusatz = f", {nicht_bekommen} Bericht(e) nicht bekommen" if nicht_bekommen else ""
            self._fortschritt(
                kennung,
                zeile=f"{name}: {len(spiele)} Spiel(e) gelesen, {karten} Karte(n){zusatz}",
            )

        if nicht_gelesen:
            self._gateway.abschluss(
                kennung,
                "gescheitert",
                "Nicht gelesen, weil DFBnet sie nicht angeboten hat: " + ", ".join(nicht_gelesen),
            )
            return
        self._gateway.abschluss(kennung, "fertig")

    def _ohne_staffel(self, kennung: str, tun: str) -> None:
        """Kein Fehler, aber auch keine stille Null.

        Ein Lauf, der "fertig, 0 geprüft" meldet, sieht aus wie einer, der
        nichts gefunden hat. Wer keine Staffel angelegt hat, soll lesen, dass
        genau das der Grund ist -- und zwar in der Liste und nicht nur im
        Protokoll.
        """
        meldung = (
            f"Keine aktive Staffel — es gibt nichts zu {tun}. Erst unter 'Staffeln' eine anlegen."
        )
        self._fortschritt(kennung, zeile=meldung)
        self._gateway.abschluss(kennung, "fertig", meldung)

    def _initialisieren(self, kennung: str, staffel_id: object) -> None:
        staffeln = self._staffeln(staffel_id)
        if not staffeln:
            self._ohne_staffel(kennung, "holen")
            return

        self._anmelden(kennung)

        # Der Verband steht in den Einstellungen: DFBnet sucht danach, und ein
        # fest verdrahtetes "Saechsischer Fussball-Verband" faende fuer jeden
        # anderen Kreisverband nichts und meldete nur, die Staffel sei nicht da.
        verband = str(self._gateway.einstellungen().get("verband") or "")

        gesamt = 0
        nicht_gefunden: list[str] = []
        for i, staffel in enumerate(staffeln):
            name = str(staffel["name"])
            self._fortschritt(
                kennung,
                schritt=f"Hole die Meldung zu {name}",
                fortschritt=dienst.fortschritt(i, len(staffeln)),
            )
            try:
                mannschaften = self._leser.mannschaften(dienst.kennung_aus(staffel), verband)
            except dienst.StaffelNichtGefunden as fehler:
                nicht_gefunden.append(name)
                self._fortschritt(kennung, zeile=f"{name}: {fehler}")
                logger.error("Meldung zu %s nicht geholt: %s", name, fehler)
                continue
            # Die Spieltage stehen in der Meisterschaftsliste, an der die
            # Initialisierung ohnehin vorbeikommt. Ohne sie meldet die Regel
            # `spieltage_unbekannt` bei **jedem** Spiel, dass die U23-Ausnahme
            # an den letzten vier Spieltagen nicht aufgehoben werden kann.
            spieltage = int(getattr(self._leser, "spieltage", 0) or 0)
            if spieltage and spieltage != int(staffel.get("spieltage") or 0):
                self._gateway.staffel_aendern(str(staffel["id"]), {"spieltage": spieltage})
                self._fortschritt(kennung, zeile=f"{name}: {spieltage} Spieltage übernommen")

            if mannschaften:
                self._gateway.mannschaften_setzen(str(staffel["id"]), mannschaften)
                gesamt += len(mannschaften)
                self._fortschritt(
                    kennung, zeile=f"{name}: {len(mannschaften)} Mannschaften übernommen"
                )
            else:
                # Eine leere Meldung ueberschreibt nichts - und darf deshalb
                # auch nicht wie ein Erfolg aussehen.
                self._fortschritt(kennung, zeile=f"{name}: nichts gemeldet, nichts geändert")

        if nicht_gefunden:
            self._gateway.abschluss(
                kennung,
                "gescheitert",
                "In DFBnet nicht gefunden: " + ", ".join(nicht_gefunden),
            )
            return

        meldung = (
            f"{gesamt} Mannschaften übernommen"
            if gesamt
            else "Es kam keine Meldung — nichts geändert"
        )
        self._gateway.abschluss(kennung, "fertig", meldung)

    # ── Die Übertragung ───────────────────────────────────────────────────

    def _uebertragungen(self) -> bool:
        """Was nach DFBnet hinaus soll — wenn es denn darf.

        **Zwei Schalter, und beide müssen an sein.** Der eine steht im
        Artefakt, der andere in der Umgebung dieses Dienstes. Eine
        Prüferfreigabe ist eine Handlung, die ein Verein sieht; sie soll nicht
        passieren, weil ein Container gestartet wurde.

        Der im Artefakt gehört jedem Staffelleiter selbst: dort kommt nur
        heraus, was sein Besitzer freigegeben hat.
        """
        stand = self._alle.uebertragung()
        erlaubnis = dienst.Erlaubnis(
            pausiert=bool(stand["pausiert"]), darf_schreiben=self._darf_schreiben
        )
        offen = int(stand["offen"])

        if not offen:
            return False

        if not erlaubnis.uebertraegt:
            logger.info(
                "%d Übertragung(en) warten, es geht nichts hinaus: %s",
                offen,
                erlaubnis.grund,
            )
            return False

        gemacht = 0
        while (zeile := self._alle.uebertragung_uebernehmen()) is not None:
            gemacht += self._uebertragungen_von(str(zeile.get("konto") or ""), zeile)
        logger.info("%d Übertragung(en) abgearbeitet", gemacht)
        return gemacht > 0

    def _uebertragungen_von(self, konto: str, erste: dict[str, Any]) -> int:
        """Alles, was ein Staffelleiter vorgemerkt hat, mit seinem Zugang.

        Am Stück und nicht in der Reihenfolge des Vormerkens: sonst meldete
        sich der Dienst bei zwei fleißigen Staffelleitern nach jeder Zeile um.

        Scheitert die Anmeldung, wird sie **nicht wiederholt**: nach ein paar
        falschen Passwörtern sperrt DFBnet das Konto. Die Zeilen scheitern dann
        alle mit demselben Grund, und der nächste Versuch ist der Knopf.
        """
        self._gateway = self._alle.fuer(konto)
        try:
            hindernis = self._fuer_uebertragung_anmelden()
            zeile: dict[str, Any] | None = erste
            gemacht = 0
            while zeile is not None:
                geklappt, meldung, aktenzeichen = (
                    (False, hindernis, "") if hindernis else self._versucht(zeile)
                )
                self._gateway.uebertragung_abschliessen(
                    str(zeile["id"]),
                    "fertig" if geklappt else "fehler",
                    meldung[:900],
                    aktenzeichen,
                )
                gemacht += 1
                zeile = self._gateway.uebertragung_uebernehmen()
            return gemacht
        finally:
            self._leser.schliessen()
            self._gateway = self._alle

    def _fuer_uebertragung_anmelden(self) -> str:
        """Sich anmelden. Gibt zurück, was dabei im Weg stand -- oder nichts."""
        if isinstance(self._leser, BeispielLeser):
            return ""
        # Zusehen gilt fuer einen Lauf, den jemand vor sich hat.
        self._leser.sichtbar = False
        try:
            self._leser.anmelden(*self._gateway.zugang())
        except Exception as fehler:
            logger.exception("Anmeldung für die Übertragung gescheitert")
            # Nur die erste Zeile: Playwright haengt an, was es eingetippt hat.
            grund = (str(fehler).splitlines() or [type(fehler).__name__])[0]
            return f"Die Anmeldung bei DFBnet ist gescheitert: {grund}"
        return ""

    def _versucht(self, zeile: dict[str, Any]) -> tuple[bool, str, str]:
        """Eine Zeile eintragen. Scheitert sie, sagt sie warum -- und hält die
        Zeilen der anderen nicht auf."""
        try:
            return self._eintragen(zeile)
        except Exception as fehler:
            logger.exception("Übertragung %s gescheitert", zeile.get("id"))
            return False, str(fehler), ""

    def _eintragen(self, zeile: dict[str, Any]) -> tuple[bool, str, str]:
        """Eine vorgemerkte Handlung in DFBnet ausführen.

        Gibt zurück: ob es geklappt hat, was zu melden ist, und -- nur bei der
        Fallanlage -- das Aktenzeichen, das DFBnet vergeben hat. Es gehört an
        den Vorgang und nicht in die Meldung: aus ihm entsteht die Mail an den
        Sportrichter, und eine Protokollzeile lässt sich nicht abschicken.

        **Hier verlässt die Software das eigene Netz.** Dass sie es darf, hat
        `_uebertragungen` schon geprüft: beide Schalter an.

        Mit den Beispieldaten wird es simuliert -- und das steht an jeder
        Zeile. Nur so lässt sich der Weg bis zum Freigeben durchklicken, ohne
        einen Verband anzufassen.
        """
        aktion = str(zeile.get("aktion") or "")
        if isinstance(self._leser, BeispielLeser):
            return True, "Simuliert — es war kein Browser bei DFBnet", ""

        if aktion == "fallanlage":
            return self._fall_anlegen(zeile)

        if aktion != "prueferfreigabe":
            # Eine Zeile auf "fertig" zu setzen, ohne dass etwas passiert ist,
            # wäre die schlimmste aller Auskünfte.
            return False, f"Die Aktion {aktion!r} ist noch nicht portiert", ""

        spiel_id = str(zeile.get("spiel_id") or zeile.get("referenz") or "")
        if not spiel_id:
            return False, "Zu dieser Übertragung steht kein Spiel", ""

        try:
            spiel = self._gateway.spiel(spiel_id)
        except Exception as fehler:
            logger.exception("Spiel %s liess sich nicht lesen", spiel_id)
            return False, f"Das Spiel liess sich nicht lesen: {fehler}", ""

        if not self._trefferliste_fuer(spiel):
            tag = dt.date.fromisoformat(str(spiel["datum"]))
            return (
                False,
                f"DFBnet führt dieses Spiel am {tag:%d.%m.%Y} nicht in der Trefferliste der "
                "Staffel. Vielleicht ist es verlegt oder abgesetzt.",
                "",
            )

        # Die Freigabe vergibt kein Aktenzeichen -- sie traegt nur einen
        # Haken, und dafuer gibt es keine Nummer.
        return (*self._leser.freigeben(str(spiel["dfbnet_id"])), "")

    def _fall_anlegen(self, zeile: dict[str, Any]) -> tuple[bool, str, str]:
        """Einen Sportgerichtsfall in DFBnet anlegen.

        **Die folgenreichste Handlung dieses Dienstes.** Sie eröffnet ein
        Verfahren gegen eine benannte Person. Vorgemerkt wird sie nur über
        einen eigenen Knopf am Vorgang, nie nebenbei beim Abhaken -- das
        Artefakt hat dort schon geprüft, dass die Pflichtangaben da sind.

        Hier wird trotzdem nochmal gelesen statt verlassen: zwischen Vormerken
        und Anlegen liegen Minuten bis Tage, und der Tatbestand, der im
        Verfahren steht, soll der sein, der jetzt am Vorgang steht.
        """
        vorgang_id = str(zeile.get("referenz") or "")
        spiel_id = str(zeile.get("spiel_id") or "")
        if not vorgang_id or not spiel_id:
            return False, "Zu dieser Übertragung fehlt der Vorgang oder das Spiel", ""

        try:
            # Dieselbe Zusammenstellung wie bei der Probe. Zwei Stellen, die
            # denselben Fall zusammensetzen, setzen ihn irgendwann verschieden
            # zusammen -- und dann prueft die Probe etwas anderes als das, was
            # hinausgeht.
            anlage = self._anlage_fuer(vorgang_id)
        except Exception as fehler:
            logger.exception("Die Angaben zum Fall liessen sich nicht lesen")
            return False, f"Die Angaben zum Fall liessen sich nicht lesen: {fehler}", ""
        fehlt = anlage.fehlende_felder()
        if fehlt:
            # Dieselbe Liste wie im Artefakt. Dass sie hier erneut geprüft
            # wird, ist Absicht: die Angaben können sich seit dem Vormerken
            # geändert haben, und ein Browser soll gar nicht erst starten.
            return False, "Es fehlt noch: " + ", ".join(fehlt) + ".", ""

        try:
            ergebnis = self._leser.fall_anlegen(anlage)
        except fallanlage.FallanlageFehler as fehler:
            logger.warning("Fallanlage gescheitert: %s", fehler)
            return False, str(fehler), ""
        except Exception as fehler:  # pragma: no cover - unerwartet
            logger.exception("Fallanlage gescheitert")
            return False, f"Die Fallanlage ist gescheitert: {fehler}", ""
        return ergebnis.erfolg, ergebnis.meldung, ergebnis.aktenzeichen

    def _trefferliste_fuer(self, spiel: dict[str, Any]) -> bool:
        """DFBnet auf den Spieltag dieses Berichts stellen.

        Der Bericht wird über den Verweis in der Trefferliste geöffnet -- über
        seine Adresse angesprungen bleibt er leer. Also muss die Liste her, die
        ihn enthält: dieselbe Staffel, derselbe Tag.
        """
        staffeln = [s for s in self._gateway.staffeln() if str(s["id"]) == str(spiel["staffel_id"])]
        if not staffeln:
            logger.warning("Zur Übertragung gibt es keine Staffel mehr")
            return False

        tag = dt.date.fromisoformat(str(spiel["datum"]))
        zeilen = self._leser.spiele(dienst.kennung_aus(staffeln[0]), tag, tag)
        return any(z.dfbnet_id == str(spiel["dfbnet_id"]) for z in zeilen)
