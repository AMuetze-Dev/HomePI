# 11 — Anmeldung und Sichtbarkeit

## Die Frage

Ein Artefakt soll eine eigenständige Website sein. Ein Staffelleiter, der
StaffelPilot benutzt, hat mit den Geräten im Haus nichts zu tun — er soll nicht
einmal erfahren, dass es sie gibt. Wie geht das, wenn alle Artefakte in einem
Prozess hinter einer Adresse laufen?

## Rechte gelten je Artefakt

Das ist die Regel, aus der alles Weitere folgt:

```
benutzer  ──┬── recht(artefakt="staffelpilot", rolle="verwalter")
            └── recht(artefakt="haushaltsbuch", rolle="leser")
```

**Es gibt keinen globalen Administrator.** Wer StaffelPilot verwaltet, hat
damit keinerlei Zugriff auf die Geräte im Haus. Ein Konto ohne Eintrag für ein
Artefakt sieht dieses Artefakt nicht — nicht als gesperrte Kachel, sondern gar
nicht.

### Wer „Administrator" ist

An genau einer Stelle definiert, und absichtlich nichts Besonderes:
**`verwalter` für das Artefakt `verwaltung`**. Geprüft mit derselben Funktion
wie jedes andere Recht.

Das Artefakt `verwaltung` ist die Oberfläche, in der Konten angelegt, gesperrt,
gelöscht und Rechte vergeben werden. Wer es darf, kann sich selbst jedes andere
Recht geben — das ist kein Loch, sondern die Definition von Administrator. Der
Unterschied zu einem globalen Administrator bleibt trotzdem: die Macht hängt an
einem Artefakt wie jede andere auch, sie steht in derselben Tabelle, und sie
lässt sich einzeln entziehen.

Zwei Regeln binden auch ihn:

|                                              |                                                                                               |
| -------------------------------------------- | --------------------------------------------------------------------------------------------- |
| Niemand nimmt sich **selbst** die Verwaltung | Er könnte es nicht zurücknehmen und säße vor einer Oberfläche, die ihn nicht mehr hineinlässt |
| Der **letzte** Verwalter bleibt              | Sonst kann diese Installation niemand mehr verwalten                                          |

Über die Oberfläche greift immer die erste: der letzte Verwalter ist
zwangsläufig der Aufrufer selbst. Die Zählung ist die Sicherung für den Weg
über die Kommandozeile, wo niemand als jemand handelt.

Drei Rollen, aufsteigend. Absichtlich nicht mehr: jede weitere Stufe macht die
Frage „darf der das?" schwerer zu beantworten, nicht leichter.

| Rolle       | gedacht für                             |
| ----------- | --------------------------------------- |
| `leser`     | ansehen                                 |
| `nutzer`    | die alltägliche Arbeit                  |
| `verwalter` | einrichten, löschen, Grundeinstellungen |

Eine höhere Rolle deckt die niedrigeren ab.

## Zugang: was das Artefakt selbst festlegt

Jedes Modul erklärt, wer es überhaupt sehen darf:

```python
from homepi_core import Modul, Zugang

modul = Modul(
    id="staffelpilot",
    titel="StaffelPilot",
    router=router,
    zugang=Zugang.GESCHUETZT,      # Voreinstellung
    mindestrolle=Rolle.LESER,      # nur bei GESCHUETZT
)
```

| `Zugang`                        | Router                   | im Manifest sichtbar für |
| ------------------------------- | ------------------------ | ------------------------ |
| `OEFFENTLICH`                   | frei erreichbar          | jeden                    |
| `GESCHUETZT` _(Voreinstellung)_ | Prüfung am ganzen Router | wer ein Recht hat        |
| `SELBST`                        | keine pauschale Prüfung  | wer ein Recht hat        |

**Die Voreinstellung ist die strengste.** Wer beim Bauen eines Artefakts nicht
über Zugriff nachdenkt, bekommt ein verschlossenes Artefakt und kein offenes.

`SELBST` ist für den Fall, dass ein Teil öffentlich sein soll und ein anderer
nicht — etwa eine öffentliche Tabellenansicht neben einer geschützten
Verwaltung. Das Artefakt prüft dann Endpunkt für Endpunkt mit `erfordert(...)`.
Im Manifest erscheint es trotzdem nur bei Rechteinhabern; sonst wäre es über
die Kachelliste wieder für alle sichtbar.

### Die öffentlichen Artefakte

`OEFFENTLICH` ist zweimal vergeben, und beide Male aus demselben Grund:
Menschen ohne Konto sollen über die Kachel hineinfinden und nicht nur über
einen weitergegebenen Link.

| Artefakt      | ohne Konto                                                           |
| ------------- | -------------------------------------------------------------------- |
| `tischtennis` | die Dashboard-Ansicht, damit kein Turnierleiter zwanzig Konten anlegt |
| `quiz`        | beitreten, antworten, buzzern, die Anzeigetafel                      |

Bei `SELBST` stünde ein Artefakt nur bei Rechteinhabern im Manifest, und ein
Besucher ohne Konto fände von der Startseite aus keinen Weg dorthin.

Der Preis ist die fehlende Prüfung am Router. Beide Artefakte tragen deshalb
an jedem Endpunkt, der nicht für Besucher gedacht ist, ihr eigenes
`erfordert(...)`, und je ein Test geht alle Routen durch:
`modules/tischtennis/tests/unit/test_anmeldung.py` verlangt bei jeder
nicht-GET-Route eine Abhängigkeit, `modules/quiz/tests/unit/test_anmeldung.py`
kennt die offenen Endpunkte **namentlich** — beim Quiz schreiben auch
Besucher, und die Kataloge darf trotz GET niemand ohne Konto lesen, denn dort
stehen die Lösungen. Ohne diese Tests wäre der vergessene Endpunkt ein
Formular, das jeder Besucher abschicken kann.

Wie das Quiz Spieler ohne Konto auseinanderhält, steht in
[`modules/quiz/README.md`](../modules/quiz/README.md): ein Token je Runde
im `httponly`-Cookie, in der Datenbank nur als SHA-256, ein Name je Runde
genau einmal.

Dass es bei diesen beiden bleibt, hält ein Test im Gateway fest: die
Artefaktliste eines Besuchers ohne Konto besteht namentlich aus `tischtennis`
und `quiz` und sonst nichts. Ein weiteres öffentliches Artefakt soll eine
Entscheidung sein, die jemand dort bestätigt, und kein Nebeneffekt.

### Warum die Prüfung am Router hängt und nicht am Endpunkt

Ein Artefakt bekommt im Lauf der Zeit Endpunkte dazu. Hängt die Prüfung an
jedem einzelnen, ist der vergessene der, der das Loch reißt. Bei
`Zugang.GESCHUETZT` hängt sie deshalb am gesamten Router — sie gilt damit auch
für Endpunkte, die es heute noch gar nicht gibt.

Zusätzliche, strengere Prüfungen bleiben möglich:

```python
@router.delete("/{id}", dependencies=[erfordert("staffelpilot", Rolle.VERWALTER)])
async def entfernen(...) -> None: ...
```

### Ein Dienst startet nicht, wenn die Prüfung wirkungslos wäre

Mountet ein Service ein nicht-öffentliches Modul, ohne `anmeldung=True` zu
setzen, wirft `create_service` beim Start. Lieber gar nicht starten als offen
stehen — ohne Anmeldung gäbe es niemanden, der die Rechte prüfen könnte, und
die Prüfung fiele stillschweigend aus.

## Ersteinrichtung: das erste Konto

Eine frische Installation hat keinen Verwalter. Wer die Adresse aufruft,
bekommt die **Einrichtungsmaske** statt der Anmeldung.

Damit nicht derjenige die Installation übernimmt, der als Erster an die frische
Adresse kommt, verlangt sie ein **Einrichtungstoken**. Das schreibt das Gateway
beim Start ins Log:

```
Diese Installation hat noch keinen Verwalter.
  Einrichtung öffnen:  <adresse>/einrichtung
  Einrichtungstoken:   <43 Zeichen, bei jedem Start neu>
  Das Token gilt bis zum nächsten Start und wird danach ersetzt.
```

```bash
docker compose -f compose.dev.yml logs gateway | grep -A3 "keinen Verwalter"
```

Lesen kann das Log nur, wer Zugriff auf die Maschine hat — damit gilt dieselbe
Bedingung wie für die Kommandozeile, nur bequemer.

### Was das Backend prüft

Bei **jedem** Aufruf, beide Bedingungen:

1. Es gibt noch keinen Verwalter.
2. Das vorgelegte Token stimmt.

| Fall                              | Antwort                                       |
| --------------------------------- | --------------------------------------------- |
| noch kein Verwalter, Token stimmt | 200, Konto angelegt und angemeldet            |
| noch kein Verwalter, Token falsch | 401 — die Einrichtung bleibt offen            |
| Verwalter vorhanden               | 409, auch mit gültigem Token                  |
| letzter Verwalter gesperrt        | 409 — eine Sperre öffnet die Tür nicht wieder |

**Dass die Oberfläche die Maske nicht anzeigt, ist keine Sicherung.** Wer
`/einrichtung` von Hand eintippt oder direkt gegen die API spricht, landet
genauso hier — und hier wird geprüft. Ein eigener Testfall hält das fest.

Das Token liegt wie ein Sitzungstoken nur als SHA-256 in der Datenbank; der
Klartext steht einmal im Log und sonst nirgends. Bei jedem Start entsteht ein
neues, damit ein vorgestern mitgelesenes wertlos ist. Ist das Log schon
weggerollt:

```bash
homepi benutzer einrichtungstoken
```

Das verweigert sich, sobald es einen Verwalter gibt — sonst wäre es ein
Zweitschlüssel, der nie ungültig wird.

## Konten anlegen

**Es gibt keinen Registrierungs-Endpunkt.** Wer ein Konto braucht, bekommt es
von einem Verwalter — in der Oberfläche unter _Verwaltung_ oder auf der
Kommandozeile.

```bash
export DATABASE_URL='postgresql+asyncpg://app:app@127.0.0.1:15432/app'

homepi benutzer anlegen aaron --artefakt staffelpilot --rolle verwalter
homepi benutzer recht aaron haushaltsbuch leser
homepi benutzer entziehen aaron haushaltsbuch
homepi benutzer passwort aaron
homepi benutzer liste

homepi benutzer anlegen neuling --startpasswort   # Dienst erzeugt eines
homepi benutzer sperren aaron       # stilllegen, Sitzungen fliegen sofort raus
homepi benutzer entsperren aaron
homepi benutzer loeschen aaron      # fragt nach; --ja fuer Skripte
```

### Ein neues Konto braucht nur einen Namen

```bash
homepi benutzer anlegen neuling --startpasswort
```

Der Dienst erzeugt ein **Startpasswort** und gibt es genau einmal aus — in der
Oberfläche als eigene Karte mit Kopierknopf, auf der Kommandozeile als Zeile
unter dem Konto. Es steht nirgends sonst: nicht in der Datenbank, nicht in
einer weiteren Antwort. Wer es wegklickt, ohne es weiterzugeben, erzeugt ein
neues.

```
xkr7-mq2n-bt9v-wpsa
```

Vier Gruppen zu vier Zeichen aus einem Alphabet **ohne** `0/O` und `1/l/I` —
es wird vorgelesen oder abgetippt, und genau dort entstehen die
Verwechslungen. Bewusst zufällig und nicht `start1234` für alle: ein festes
Standardpasswort ist nach dem ersten Aushang kein Passwort mehr.

**Der Benutzer ersetzt es beim ersten Anmelden.** Bis dahin kommt sein Konto an
**kein** Artefakt — auch nicht an eines, für das er längst ein Recht hat:

|                                                     |                                                 |
| --------------------------------------------------- | ----------------------------------------------- |
| `POST /auth/anmelden`                               | geht, Antwort enthält `passwort_wechseln: true` |
| `GET /auth/ich`, `/auth/abmelden`, `/auth/passwort` | gehen                                           |
| `GET /<artefakt>/…`                                 | **403**                                         |
| `GET /module`                                       | so viel wie für einen Besucher                  |

Die Prüfung sitzt in `hole_benutzer` — also an der Stelle, über die **jedes**
Artefakt seinen Benutzer bekommt, auch ein selbstprüfendes. Die Maske im
Frontend führt dorthin; sie sichert nichts.

### Ein Verwalter tippt nie ein Passwort

Weder beim Anlegen noch beim Zurücksetzen. Beides erzeugt ein Startpasswort,
zeigt es einmal an und stellt das Konto auf Wechsel — am fremden Konto wie am
eigenen, ohne Ausnahme.

Der Grund: ein Passwort, das ein Verwalter tippt, kennt er danach. Er hätte
Zugang zu einem fremden Konto, und niemand könnte unterscheiden, wer gehandelt
hat. Erzeugen, einmal anzeigen, weitergeben lassen — damit endet sein Wissen
darüber beim nächsten Anmelden des Benutzers.

Die Regel steht nicht nur in der Oberfläche, sondern im Vertrag:

|                                          |                                                                   |
| ---------------------------------------- | ----------------------------------------------------------------- |
| `POST /verwaltung/benutzer`              | kennt kein Feld `passwort`; wer eines mitschickt, bekommt **422** |
| `PUT /verwaltung/benutzer/<id>/passwort` | nimmt **keinen Körper**; die Antwort enthält das erzeugte         |

Abgelehnt statt still verworfen, und das ist der Unterschied, auf den es
ankommt: still verworfen gäbe der Verwalter ein Passwort weiter, das nie
gesetzt wurde, und der Benutzer stünde vor einer Anmeldung, die ihn nicht
kennt.

Am eigenen Konto gilt dieselbe Regel, mit spürbarer Folge: die laufende
Sitzung bleibt, kommt aber an kein Artefakt mehr, bis das Passwort ersetzt ist.
Genau das führt zur Wechselmaske. Ein Passwort, das einmal auf einem Bildschirm
stand, ist keines zum Behalten.

Das eigene Passwort zu **ändern** — mit dem alten als Nachweis — geht
weiterhin über `POST /auth/passwort`.

Der Wechsel beendet alle **anderen** Sitzungen des Kontos. Die laufende bleibt:
wer gerade sein Passwort geändert hat, sitzt davor und hat sich ausgewiesen.
Ihn hinauszuwerfen hieße, ihn nach einem erzwungenen Erstwechsel auf die
Anmeldeseite zu schicken.

Dasselbe in der Oberfläche: Artefakt **Verwaltung**. Dort lassen sich Konten
anlegen, sperren, löschen, Passwörter zurücksetzen und Rollen je Artefakt
vergeben.
Sichtbar ist es nur für Verwalter — wie jedes andere Artefakt auch.

`sperren` statt `loeschen` ist der uebliche Fall: jemand ist ausgeschieden,
seine Daten sollen aber zuordenbar bleiben. Beides beendet laufende Sitzungen
sofort — ohne das waere die Sperre bis zu vierzehn Tage wirkungslos.

Zum Durchklicken der Oberfläche gibt es einen eigenen Befehl. Er legt ein
Konto mit Rechten auf **jedem** geladenen Artefakt an und gibt sein festes
Passwort aus — und bricht ab, solange `ENVIRONMENT` nicht ausdrücklich auf
`entwicklung` steht:

```bash
homepi benutzer testkonto        # oder: make dev-testkonto
```

Das Passwort wird abgefragt, **nie als Argument übergeben** — als Argument
stünde es in der Shell-Historie und in der Prozessliste. Für Skripte und die
CI gibt es `--passwort-stdin`:

```bash
printf '%s' "$PW" | homepi benutzer anlegen rauchtest --passwort-stdin
```

Auf dem Pi läuft dasselbe im Gateway-Container:

```bash
docker compose exec gateway \
  homepi benutzer anlegen aaron --artefakt staffelpilot --rolle verwalter
```

## Schlüssel & Dienste

API-Schlüssel und Adressen fremder Dienste trägt ein Verwalter unter
**Verwaltung → Schlüssel & Dienste** ein, ohne Neustart. Vier Regeln:

- **Ein Geheimnis kommt nie zurück.** Die Seite zeigt die letzten vier Zeichen
  und wer es wann geändert hat. Im Log steht nur der Name der Variable.
- **Ändern braucht das eigene Passwort**, nicht nur eine offene Sitzung.
  Fehlversuche zählen mit denen der Anmeldung zusammen.
- **Eine neue Adresse verlangt das Token neu.** Sonst ließe sich ein
  verborgener Wert an einen fremden Server schicken und dort ablesen.
- **Verschlüsselt** wird mit `HOMEPI_SCHLUESSEL` aus der `.env`, ersatzweise mit
  `STAFFELPILOT_SCHLUESSEL`. Geht er verloren, steht dort „unlesbar“, und die
  Werte werden neu eingetragen.

Nicht auf dieser Seite, und das bleibt so: Datenbankpasswörter, Domain,
Adressen im Netz und die Hauptschlüssel. Sie werden gebraucht, bevor HomePI
läuft, und die `.env` selbst zu bearbeiten hieße, dem aus dem Internet
erreichbaren Gateway Zugriff auf den Pi zu geben.

Wie ein Artefakt seine Dienste anmeldet: [09-artefakt-bauen.md](09-artefakt-bauen.md).

## Wie es technisch funktioniert

|                  |                                                        |
| ---------------- | ------------------------------------------------------ |
| Passwörter       | Argon2id, 64 MB, t=2, p=1 — rund 100 ms auf einem Pi 5 |
| Sitzungstoken    | 256 Bit aus `secrets`                                  |
| in der Datenbank | **nur** der SHA-256 des Tokens                         |
| Cookie           | `httponly`, `SameSite=Lax`, `secure` in Produktion     |
| Dauer            | 14 Tage, Verlängerung erst im letzten Tag              |

Ein Datenbankabzug enthält damit keine lebenden Sitzungen. Ein XSS-Fund im
Frontend liefert kein Token (`httponly`). Kein bcrypt: dessen 72-Byte-Grenze
schneidet lange Passphrasen still ab.

Warum SHA-256 für das Token und Argon2 für das Passwort: ein Passwort ist
ratbar und muss teuer sein. Ein Token aus 256 Zufallsbits ist es nicht — und es
wird bei **jeder** Anfrage geprüft. Argon2 an dieser Stelle hieße 100 ms pro
Seitenaufruf.

Die Passwortregel ist **Länge, nicht Zeichenklassen**: mindestens zwölf
Zeichen. Eine erzwungene Sonderzeichenregel erzeugt `Passwort1!` und macht
nichts besser.

Ein unbekannter Benutzername und ein falsches Passwort sind von außen nicht zu
unterscheiden — auch nicht an der Antwortzeit. Bei fehlendem Konto wird
trotzdem einmal gehasht.

Ein Passwortwechsel meldet alle **anderen** Geräte ab. Wer sein Passwort
ändert, tut das oft genau deshalb. Die laufende Sitzung bleibt bestehen.

## Was das Gateway nach außen preisgibt

| Endpunkt                 | ohne Anmeldung                                         |
| ------------------------ | ------------------------------------------------------ |
| `GET /health`            | Zustand, keine Namen                                   |
| `GET /info`              | Version, Umgebung, **Anzahl** der Module — keine Namen |
| `GET /module`            | nur die öffentlichen Artefakte, nie ein 401            |
| `GET /openapi.json`      | in Produktion abgeschaltet                             |
| `GET /auth/einrichtung`  | ein Ja oder Nein, sonst nichts                         |
| `POST /auth/einrichtung` | 409, sobald es einen Verwalter gibt                    |
| `GET /<artefakt>/…`      | 401 ohne Anmeldung, 403 ohne Recht                     |

`/module` antwortet bewusst auch anonym mit 200. Ein Besucher der öffentlichen
Seite soll die Seite sehen, für die er gekommen ist, und keinen 401.

Das OpenAPI-Schema listet jeden Pfad jedes Artefakts, auch die, die der
Aufrufer nicht sehen darf. Auf einem Dienst mit Anmeldung ist das ein
Verzeichnis der internen Artefakte — in Produktion deshalb zu. In der
Entwicklung bleibt es offen, sonst fehlte die generische Ansicht.

### Was hier noch offen ist

Ein Aufruf von `/haushaltsbuch/` beantwortet sich für einen Angemeldeten ohne
Recht mit **403**, nicht mit 404. Damit weiß er, dass es dieses Artefakt gibt.
Das ist die ehrliche HTTP-Semantik und macht Fehlersuche möglich; die
vollständige Trennung einer öffentlichen Website von den internen Artefakten
leistet erst der Reverse Proxy, der auf einem öffentlichen Host nur
`/api/<artefakt>` und `/auth/…` durchlässt. Das ist noch nicht gebaut; die
Netz-Topologie, in die es sich einfügt, steht in
[03-architecture.md](03-architecture.md).

## Im Frontend

```tsx
import { useAnmeldung } from "../anmeldung/kontext";

const { zustand, benutzer, darf, abmelden } = useAnmeldung();

if (darf("staffelpilot", "verwalter")) {
  // Knopf anzeigen
}
```

`zustand` ist `"laedt" | "angemeldet" | "abgemeldet"`. Das `laedt` ist ein
eigener Zustand und kein `null`: sonst blitzt bei jedem Seitenaufruf kurz das
Anmeldeformular auf, obwohl der Benutzer angemeldet ist.

`darf(...)` blendet **Bedienelemente** aus. Es ist keine Sicherheitsmaßnahme —
geprüft wird im Backend, und zwar nochmal.

Jede Anfrage braucht `credentials: "include"`, sonst schickt der Browser das
Cookie nicht mit. Das erledigt `schnittstelle()` aus `src/api/schnittstelle.ts`
für jedes Artefakt; ein eigenes `fetch` daneben ist die Stelle, an der es
vergessen wird — der Vorlage für neue Artefakte ist genau das passiert.

## Tests

Lokal und in der CI:

```bash
# Unit: reine Entscheidungen, Millisekunden
uv run pytest tests/unit/test_auth_dienst.py tests/unit/test_modules.py

# Verdrahtung: hängt die Prüfung wirklich am Router?
uv run pytest tests/unit/test_modul_zugriff.py

# Gegen echtes Postgres: der ganze Weg mit Cookie
uv run pytest -m integration
```

Die Rauchtests gegen eine laufende Instanz brauchen ein Konto — sonst ist das
Manifest berechtigterweise leer und sie prüfen nichts mehr:

```bash
HOMEPI_SMOKE_BENUTZER=rauchtest HOMEPI_SMOKE_PASSWORT=… pytest -m smoke
```

Ohne diese Variablen überspringen sich die betroffenen Tests ausdrücklich,
statt auf einer leeren Liste stillschweigend grün zu werden.

Der schärfste dieser Tests holt die Artefaktliste aus der angemeldeten Sitzung
und ruft jeden Pfad daraus mit einem **frischen Client ohne Cookie** auf. Wäre
ein als `geschuetzt` deklariertes Artefakt versehentlich offen, fiele es genau
dort auf — und sonst nirgends.
