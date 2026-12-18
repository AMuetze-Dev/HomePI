# homepi-haushaltsbuch

Konten, Fixkosten und Rücklagen — für einen Haushalt mit zwei Geldbeuteln.

Artefakt im HomePI-Gateway. Grundgeruest kommt aus `homepi-core`:
Einstellungen, Logging, `/health`, `/info`, Fehlerformat, Anfrage-Kennung.

**Fuer Agenten: [AGENTS.md](AGENTS.md)** — dort steht, wie hier gearbeitet wird.

---

## Was es loest

Ein gemeinsames Konto, von dem die gemeinsamen Kosten abgehen, und zwei
Gehaltskonten, von denen beide ihren Anteil einzahlen. Dazu Kosten, die nicht
monatlich kommen: die Kfz-Versicherung wird einmal im Januar abgebucht, also
liegt jeden Monat ein Zwoelftel auf dem Sparkonto bereit.

Dieses Artefakt rechnet das aus. Es ist ein **Plan**, keine Buchhaltung: es
kennt keine Kontostaende und keine einzelnen Umsaetze. Es beantwortet eine
Frage — *wer zahlt diesen Monat wie viel wohin ein, und was muss zurueckgelegt
sein?*

## Die fuenf Begriffe

| | |
|---|---|
| **Person** | Wer am Haushalt beteiligt ist. Nicht derselbe wie ein HomePI-Benutzer: ein Haushalt laesst sich sonst nicht fuehren, solange nicht beide ein Konto auf dem Pi haben |
| **Konto** | Wo Geld liegt. Ohne Inhaber ist es gemeinschaftlich — und nur dort gibt es etwas aufzuteilen. Die Art (`verteiler`, `verbrauch`, `sparen`, `ruecklage`) sagt, wozu es da ist |
| **Kategorie** | Fasst Posten zusammen. `zaehlt_als_sparen` trennt Ruecklage und Anlage vom Verbrauch — davon haengt die Sparquote ab |
| **Posten** | Eine wiederkehrende Buchung. `betrag` ist immer das, was die **Bank abbucht**; die Monatsrate wird gerechnet, nie gespeichert |
| **Anteil** | Wie viel eines gemeinsamen Postens auf eine Person entfaellt — als Gewicht (1:2), nicht als Prozent |
| **Anlage** | Ein Posten ohne festen Betrag: Er nimmt `anlage_gewicht` Anteile an dem, was seiner Person uebrig bleibt. Vier ETFs mit 10/50/30/10 teilen sich den Ueberschuss in diesem Verhaeltnis |

## Vier Entscheidungen, die nicht offensichtlich sind

**Gewichte statt Prozent.** „1:2" bleibt richtig, wenn sich der Betrag aendert;
„33,3 % / 66,7 %" nicht, und die Summe muss nirgends 100 ergeben.

**Die Anlage haengt an den Kosten, nicht an einer Zahl.** Ein ETF-Sparplan mit
festem Betrag ist jeden Monat entweder zu vorsichtig oder zu mutig — und wird
deshalb nie nachgepflegt. Ein Anlageposten bekommt stattdessen, was nach allen
Kosten uebrig bleibt, abzueglich des **Sockels** der Person: der Puffer, der
auf dem Konto liegen bleibt. Zieht eine Versicherung an, sinkt die Sparrate im
selben Monat von selbst. Gerechnet wird in zwei Durchgaengen (zuerst der
Haushalt ohne die Anlageposten, dann ihre Verteilung) — sonst liefe die
Rechnung im Kreis. Siehe `dienst.anlagebetraege`.

Zwei Grenzen gehoeren dazu: Ein Anlageposten liegt auf einem **persoenlichen**
Konto, denn der Ueberschuss ist der einer Person; und er ist nie negativ — wer
mehr ausgibt als einnimmt, legt nichts an.

**Die Monatsrate wird aufgerundet.** 169 Euro im Jahr sind 14,0833 im Monat.
Kaufmaennisch gerundet legt man zwoelfmal 14,08 zurueck und hat 168,96 — vier
Cent zu wenig, genau in dem Monat, in dem die Bank zugreift. Lieber zwoelf
Cent zu viel auf dem Sparkonto.

**Ein Betrag wird nach der Methode des groessten Restes geteilt.** Naiv
gerundet fehlen bei 1133,47 im Verhaeltnis 1:2 drei Cent im Monat —
unauffaellig genug, um ein Jahr lang niemandem aufzufallen, und teuer genug,
um dann niemanden zu finden. `dienst.aufteilen` rechnet in ganzen Cent, und
die Teile ergeben wieder genau den Betrag.

## Die vier Flaechen

| | |
|---|---|
| **Monatsplan** | Je Person eine Bilanz: Einkommen, feste Kosten, Sparen, was uebrig bleibt. Dazu die Umbuchungen - wer von welchem Konto wie viel auf welches ueberweist -, was die Bank in diesem Monat abbucht und wie viel Ruecklage bereitliegen muss |
| **Geldfluss** | Ein Sankey in vier Stufen: jede Einnahme, ihre Summe, die Kategorien, die einzelnen Posten. Die Ansicht fuer jemanden, der dieses Artefakt nicht kennt |
| **Posten** | Alles anlegen, pausieren, entfernen. Ein Posten wird pausiert und nicht geloescht, wenn er nur gerade nicht laeuft |
| **Konten & Personen** | Stammdaten, mit einem Knopf fuer die ueblichen Kategorien |

Das Sankey ist von Hand gezeichnet (`sankey.ts`). Welcher Knoten in welcher
Spalte steht, rechnet das **Backend** (`dienst.flussbild`) — wie weit rechts
etwas steht, ist eine Aussage ueber den Haushalt und keine ueber Pixel. Die
Oberflaeche macht daraus nur Baender. `d3-sankey` waeren 40 kB fuer hundert
Zeilen Rechnung.

**Wer wovon welchen Teil zahlt, steht mit Absicht nicht im Sankey.** Frueher
liefen die Anteile beider Personen als eigene Baender ueber die Konten; weil
sich zwei Personen fast alles teilen, kreuzte jedes Band jedes andere. Heute
laeuft alles durch eine Summe, und rechts davon hat jeder Knoten genau eine
Quelle - dort kann sich nichts kreuzen. Die Aufteilung steht im Monatsplan (je
Person und Kategorie) und unter Posten (je Zeile). Jede Stufe geht auf den Cent
auf: Ein Ueberschuss endet als "Bleibt uebrig" neben den Kategorien, ein
Fehlbetrag steht als eigene Quelle neben den Einnahmen.

Die **Umbuchungen** (`dienst.umbuchungen`) rechnen je Person und Konto, was
dort abgeht, abzueglich dessen, was dort hereinkommt; auf dem gemeinsamen
Konto mit dem Anteil der Person. Ueberwiesen wird vom Verteilerkonto, ohne
eines vom Konto mit dem meisten Einkommen. Bleibt auf dem gemeinsamen Konto
etwas uebrig, geht es zurueck, denn der Monatsplan rechnet es der Person zu;
auf einem eigenen Konto bleibt es liegen. Zusammen ergeben die Ueberweisungen
aufs gemeinsame Konto genau dessen Bedarf.

## Rechte

`Rolle.LESER` sieht alles und aendert nichts, `Rolle.VERWALTER` darf schreiben.
Das ist kein Beiwerk: so kann die zweite Person im Haushalt den Geldfluss
ansehen, ohne dass ihr versehentlich eine Miete verrutscht.

```bash
homepi benutzer recht <name> haushaltsbuch leser
```

## Bank verbinden (einmal je Person, etwa fuenf Minuten)

Gelesen wird ueber **Enable Banking** - ein zugelassener Kontoinformations-
dienst nach PSD2. Nur lesend: Einen Zahlungsweg gibt es in diesem Code nicht,
ein Test sorgt dafuer, dass es so bleibt. Jede Person nimmt **ihre eigene**
App und gibt **ihre eigenen** Konten frei - fuer die private Nutzung kostet
das nichts.

1. Auf `enablebanking.com` mit der eigenen E-Mail-Adresse anmelden (Link per
   Mail, kein Passwort).
2. *Applications* -> neue App: Umgebung **Production**, Name beliebig.
   Schluessel im Browser erzeugen lassen - die Datei `<App-ID>.pem` wird
   heruntergeladen. Sie ist der Zugang; nicht weitergeben, nicht in Chats
   kopieren.
3. Als erlaubte Rueckkehradresse (*Redirect URL*) eintragen - die Seite
   *Buchungen* zeigt die passende Adresse an, ueber das Internet ist es
   `https://homelab.taildf47f7.ts.net/modul/haushaltsbuch/buchungen`.
4. Die App mit **Activate by linking accounts** freischalten und dabei die
   eigenen Konten verknuepfen (DKB, Consorsbank, C24, Trade Republic). Nur
   diese Konten kann die App spaeter lesen.
5. Im Haushaltsbuch unter *Buchungen -> Bank*: .pem-Datei waehlen (die App-ID
   fuellt sich aus dem Dateinamen), **App hinterlegen**.
6. **Bank hinzufuegen** -> Bank waehlen -> **Weiter zur Bank** -> dort
   anmelden und in der Bank-App bestaetigen. Zurueck im Haushaltsbuch kommen
   die letzten zwoelf Monate.

Danach holt der Pi jede Nacht um halb sechs, was neu ist; *Jetzt abrufen*
geht zusaetzlich, aber Banken erlauben ohne Kunden nur etwa vier Abrufe am
Tag. Eine Freigabe gilt 90 bis 180 Tage; sieben Tage vorher erinnert der
Ueberblick, *Erneuern* fuehrt wieder ueber die Bank-App.

Trade Republic liefert ueber PSD2 nur Betrag und Tag, keinen Namen - dort
hilft weiter der Kontoauszug als Datei. Was schon per Datei kam, kommt per
Bank nicht noch einmal (und umgekehrt).

Voraussetzung auf dem Pi: In der `.env` steht `HOMEPI_SCHLUESSEL` oder
`STAFFELPILOT_SCHLUESSEL` - damit wird der App-Schluessel verschluesselt.
Fehlt beides, sagt die Seite das statt eines Formulars.

## Was bewusst fehlt

| | |
|---|---|
| Umbuchungen als Posten | Dass vom Verteilerkonto aufs Verbrauchskonto umgebucht wird, folgt aus den Ausgaben dort — es noch einmal einzutragen hiesse, zwei Zahlen fuer denselben Sachverhalt zu pflegen |
| Woechentliche Intervalle | Eine Ruecklage rechnet in Monaten. Ein woechentlicher Posten ist hier ein monatlicher mit anderem Betrag |

---

## Entwickeln

```bash
make dev                  # Umgebung hoch (Frontend 5173, API 18000)
uv sync
uv run ptw . --now        # Unit-Tests im Watch-Modus
```

Integrationstests brauchen die laufende Datenbank:

```bash
HOMEPI_TEST_DATABASE_URL='postgresql+asyncpg://app:app@127.0.0.1:15432/test' uv run pytest -m 'not smoke'
```

## Ausrollen

```bash
homepi deploy -s haushaltsbuch
```

Danach erscheint die Kachel auf der Startseite - ohne Frontend-Aenderung.
