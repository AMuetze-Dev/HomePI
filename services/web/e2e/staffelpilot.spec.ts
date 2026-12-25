import { expect, test, type Page } from "@playwright/test";

/**
 * Ein Artefakt in der Liste der Startseite.
 *
 * Seit die Dauerleiste weg ist, steht jeder Name an genau einer Stelle
 * gleichzeitig. Trotzdem ein eigener Helfer: Er sagt, WO gegriffen wird,
 * und scheitert deutlich, wenn die Schritte unten einmal nicht mehr auf der
 * Startseite stehen.
 */
function artefakt(page: Page, name: string | RegExp) {
  return page.getByRole("list", { name: "Anwendungen" }).getByRole("link", { name });
}

/**
 * Ein Bereich innerhalb des geöffneten Artefakts - die Leiste über dem
 * Inhalt.
 *
 * Eigene Leiste statt der ganzen Seite, weil "Übersicht" mehrfach vorkommt:
 * als Bereich von StaffelPilot und als Eintrag in der Navigationsfläche.
 */
function bereich(page: Page, name: string) {
  return page
    .getByRole("navigation", { name: "Bereiche" })
    .getByRole("link", { name, exact: true });
}

/** Wartet, bis die Sitzung wirklich steht: das Kürzel in der Kopfzeile. */
function konto(page: Page) {
  return page.getByRole("banner").getByRole("button", { name: /^Konto von / });
}

/**
 * Der Weg eines Staffelleiters — von der leeren Installation bis zur
 * freigegebenen Übertragung.
 *
 * Was die Komponententests **nicht** sehen können: dass der Prüfdienst den
 * Auftrag wirklich übernimmt, dass eingespielte Spiele in der Warteschlange
 * ankommen und dass eine Freigabe am Ende wirklich als erledigt zurückkommt.
 * Genau dieser Weg war der, auf dem ‚0 geprueft, 0 Befunde' stand, obwohl gar
 * keine Staffel da war.
 *
 * **Die Übertragung ist simuliert**, und sie sagt das an jeder Zeile: es
 * läuft kein Browser nach DFBnet. Alles davor ist echt — echtes Gateway,
 * echte Datenbank, echter Prüfdienst-Container.
 *
 * Die Tests bauen aufeinander auf und laufen in dieser Reihenfolge
 * (`fullyParallel: false`, ein Worker).
 */

const STAFFEL = "Stadtliga C";
const VERWALTER = {
  name: "staffelleiterin",
  passwort: "korrekt-pferd-batterie-heftklammer",
};

/** So lange darf der Prüfdienst brauchen. Er fragt alle zwei Sekunden nach. */
const DIENST_WARTET = 30_000;

test.describe.configure({ mode: "serial" });

test.describe("Ein Staffelleiter richtet ein und prüft", () => {
  test("die Installation gehört ihr, sobald sie sich einrichtet", async ({ page }) => {
    await page.goto("/");

    const token = process.env.E2E_EINRICHTUNGSTOKEN;
    expect(token, "E2E_EINRICHTUNGSTOKEN fehlt — siehe make e2e").toBeTruthy();

    await expect(page.getByRole("heading", { name: "Ersteinrichtung" })).toBeVisible();
    await page.getByLabel("Einrichtungstoken").fill(token!);
    await page.getByLabel("Benutzername").fill(VERWALTER.name);
    await page.getByLabel("Passwort", { exact: true }).fill(VERWALTER.passwort);
    await page.getByLabel("Passwort wiederholen").fill(VERWALTER.passwort);
    await page.getByRole("button", { name: /Einrichten|Anlegen|Konto/ }).click();

    await expect(konto(page)).toBeVisible();
  });

  test("StaffelPilot sieht sie erst mit dem Recht darauf", async ({ page }) => {
    // Es gibt keinen globalen Administrator: wer die Verwaltung verwaltet,
    // hat damit kein Recht auf die Spielberichte.
    await anmelden(page);

    await expect(page.getByRole("link", { name: "StaffelPilot" })).toHaveCount(0);

    await artefakt(page, /Verwaltung/).click();
    // Die Rechte stehen in der aufgeklappten Zeile des Kontos. Ohne
    // Anzeigenamen traegt die Zeile den Benutzernamen.
    await page.getByRole("button", { name: new RegExp(`^${VERWALTER.name}`) }).click();
    await page.getByLabel("StaffelPilot").selectOption("verwalter");

    await expect(page.getByLabel("StaffelPilot")).toHaveValue("verwalter");
  });

  test("die Übersicht führt zuerst in die Einrichtung", async ({ page }) => {
    // Ohne DFBnet-Zugang und ohne Staffel bleibt jede Liste leer. Der Weg
    // dorthin steht in `einrichtung.spec.ts`; diese Reise prüft die Bedienung
    // und schließt ihn deshalb gleich wieder -- genau dafür gibt es den
    // Ausgang. Ein Weg, der sich nicht schließen lässt, ist eine Sackgasse.
    await anmelden(page);
    await artefakt(page, "StaffelPilot").click();

    await expect(
      page.getByRole("list", { name: "Schritte der Einrichtung" }),
    ).toBeVisible();
    await page.getByRole("button", { name: /Später/ }).click();

    // "Später" führt in die Spielprüfung -- dort wird gearbeitet.
    await expect(page).toHaveURL(/\/modul\/staffelpilot\/spiele$/);

    // Und die Übersicht zeigt jetzt den ehrlichen Erstzustand, statt wieder
    // in den Weg zu führen: abgehakt heißt abgehakt.
    await bereich(page, "Übersicht").click();
    await expect(page.getByText("Keine aktive Staffel")).toBeVisible();
    await expect(page.getByRole("button", { name: "Staffeln verwalten" })).toBeVisible();
  });

  test("ein Prüflauf ohne Staffel nennt den Grund statt einer Null", async ({ page }) => {
    // Das war die verwirrende Auskunft: fertig, null geprüft, null Befunde -
    // und der Grund stand nirgends.
    await zuStaffelpilot(page);
    await bereich(page, "Prüflauf").click();
    await page.getByRole("button", { name: "Prüflauf anfordern" }).click();

    const verlauf = page.getByRole("list", { name: "Bisherige Läufe" });
    await expect(verlauf.getByText(/Keine aktive Staffel/)).toBeVisible({
      timeout: DIENST_WARTET,
    });
    await expect(verlauf.getByText(/0 geprüft/)).toHaveCount(0);
  });

  test("sie legt eine Staffel an", async ({ page }) => {
    await zuStaffelpilot(page);
    await bereich(page, "Staffeln").click();

    // Das Formular steht nicht dauernd offen - erst der Knopf im Kopf.
    await page.getByRole("button", { name: "Staffel anlegen" }).click();
    await page.getByRole("textbox", { name: "Name" }).fill(STAFFEL);
    await page.getByRole("textbox", { name: "Spielklasse" }).fill("3.Kreisliga (C)");
    await page.getByRole("textbox", { name: "Saison" }).fill("26/27");
    // exact: sonst trifft "Anlegen" auch "Staffel anlegen" im Kopf.
    await page.getByRole("button", { name: "Anlegen", exact: true }).click();

    await expect(
      page.getByRole("list", { name: "Staffeln" }).getByText(STAFFEL),
    ).toBeVisible();
  });

  test("der DFBnet-Zugang lässt sich hinterlegen", async ({ page }) => {
    await zuStaffelpilot(page);
    // Seit dem 30.11.2026 ein Abschnitt der Einstellungen, keine eigene
    // Fläche in der Leiste mehr.
    await bereich(page, "Einstellungen").click();
    await expect(page.getByRole("heading", { name: "DFBnet-Zugang" })).toBeVisible();

    await page.getByLabel("Benutzerkennung").fill("beispiel");
    await page.getByLabel("Passwort", { exact: true }).fill("nur-ein-platzhalter");
    await page.getByRole("button", { name: "Zugang hinterlegen" }).click();

    await expect(page.getByText(/Hinterlegt für/)).toBeVisible();
  });

  test("Saisondaten holen bringt die Mannschaften", async ({ page }) => {
    await zuStaffelpilot(page);
    await bereich(page, "Prüflauf").click();
    await page.getByRole("button", { name: "Saisondaten holen" }).click();

    await expect(
      page.getByRole("list", { name: "Bisherige Läufe" }).getByText(/Mannschaften/),
    ).toBeVisible({ timeout: DIENST_WARTET });

    await bereich(page, "Staffeln").click();
    await page.getByRole("button", { name: new RegExp(STAFFEL) }).click();

    const mannschaften = page.getByRole("list", { name: "Mannschaften" });
    await expect(mannschaften).toBeVisible();
    // Die Spielgemeinschaft muss als "prüfen" dastehen - dafür gibt es die
    // Ansicht.
    await expect(mannschaften.getByText("prüfen").first()).toBeVisible();
  });

  test("die Testumgebung nimmt erfundene Spiele an", async ({ page }) => {
    // Hier gibt es kein DFBnet - der Prüfdienst erfindet seine Spiele. Seit
    // das Artefakt seine Liste selbst hütet, weist es solche Läufe ab
    // ("Beispieldaten sind nicht erlaubt", 409), solange niemand das
    // ausdrücklich erlaubt. Genau das tut ein Staffelleiter, der das Programm
    // zum Durchklicken ausprobiert - und genau das tut deshalb diese Reise.
    // Ohne diesen Schritt wartet der nächste dreißig Sekunden auf einen Lauf,
    // der nie ankommt.
    await zuStaffelpilot(page);
    await bereich(page, "Einstellungen").click();

    const schalter = page.getByRole("checkbox", { name: /Beispieldaten annehmen/ });
    await schalter.check();
    await page.getByRole("button", { name: "Speichern" }).click();

    await expect(page.getByText("Gespeichert.")).toBeVisible();
    await expect(schalter).toBeChecked();
  });

  test("ein Prüflauf bringt Spielberichte", async ({ page }) => {
    await zuStaffelpilot(page);
    await bereich(page, "Prüflauf").click();
    await page.getByRole("button", { name: "Prüflauf anfordern" }).click();

    await expect(
      page.getByRole("list", { name: "Bisherige Läufe" }).getByText(/geprüft/),
    ).toBeVisible({ timeout: DIENST_WARTET });

    await bereich(page, "Spielprüfung").click();
    await expect(page.getByRole("list", { name: "Spielberichte" })).toBeVisible();
  });

  test("ein Befund lässt sich nicht übergehen", async ({ page }) => {
    await zuStaffelpilot(page);
    await bereich(page, "Spielprüfung").click();

    await ersterBerichtMitBefunden(page);
    await page.getByRole("button", { name: "Abhaken" }).click();

    await expect(page.getByRole("alert")).toContainText(/Entscheidung/);
  });

  test("entschieden und abgehakt", async ({ page }) => {
    await zuStaffelpilot(page);
    await bereich(page, "Spielprüfung").click();
    await ersterBerichtMitBefunden(page);

    // Alle offenen Befunde zur Kenntnis nehmen.
    for (;;) {
      const knopf = page.getByRole("button", { name: "Zur Kenntnis genommen" }).first();
      if ((await knopf.count()) === 0) break;
      await knopf.click();
      await expect(knopf)
        .toHaveCount(0, { timeout: 5000 })
        .catch(() => undefined);
    }

    await page.getByRole("button", { name: "Abhaken" }).click();
    await expect(page.getByRole("button", { name: "Haken entfernen" })).toBeVisible();
  });

  test("das Abhaken merkt die Freigabe vor", async ({ page }) => {
    await zuStaffelpilot(page);
    await bereich(page, "Prüflauf").click();

    const zahlen = page.getByRole("list", { name: "Übertragung" });
    await expect(zahlen.getByText("vorgemerkt")).toBeVisible();
    await expect(page.getByText(/Die Übertragung ist angehalten/)).toBeVisible();
  });

  test("freigegeben wird sie simuliert erledigt", async ({ page }) => {
    // Der Prüfdienst trägt nichts in DFBnet ein - er meldet die Zeile als
    // simuliert erledigt. Genau das ist der Teil, der sich hier nicht echt
    // prüfen lässt, und er sagt es selbst.
    await zuStaffelpilot(page);
    await bereich(page, "Prüflauf").click();

    await page.getByRole("button", { name: "Übertragung freigeben" }).click();

    const zahlen = page.getByRole("list", { name: "Übertragung" });
    await expect(zahlen.getByText("eingetragen")).toBeVisible();
    await expect(async () => {
      const text = await zahlen.textContent();
      expect(text).toMatch(/1[\s\S]*eingetragen|eingetragen[\s\S]*1/);
    }).toPass({ timeout: DIENST_WARTET });
  });

  test("die Regeln stehen da, und der Quelltext dazu", async ({ page }) => {
    // Die neun mitgelieferten Prüfungen lagen einmal nur im Ordner des
    // Dienstes: die Oberfläche zeigte "Keine eigenen Regeldateien", obwohl
    // neun liefen. Dass sie herüberkommen, passiert beim ersten Lauf -- und
    // der ist in dieser Reise längst gewesen.
    await zuStaffelpilot(page);
    // Seit dem 30.11.2026 stehen die Regeldateien unten auf "Regeln".
    await bereich(page, "Regeln").click();

    const dateien = page.getByRole("list", { name: "Regeldateien" });
    await expect(dateien.getByText("10_altersklassen.py")).toBeVisible();

    // Und sie lassen sich öffnen: ein Feld mit Zeilennummern, kein leeres
    // Kästchen.
    await dateien.getByRole("button", { name: /10_altersklassen\.py/ }).click();
    await expect(page.getByRole("textbox", { name: "Quelltext" })).toBeVisible();
    await expect(page.getByRole("textbox", { name: "Quelltext" })).toHaveValue(/@regel/);
  });

  test("die Regelübersicht nennt, was geprüft wird", async ({ page }) => {
    await zuStaffelpilot(page);
    await bereich(page, "Regeln").click();

    await expect(
      page.getByRole("list", { name: "Bestätigung und Freigabe" }),
    ).toBeVisible();

    // Die Werte kommen vom Prüfdienst: er meldet, was einstellbar ist.
    await page.getByRole("button", { name: /Bestätigung zu spät/ }).click();
    await expect(page.getByLabel("Kulanz (Stunden)")).toHaveValue("0");
  });

  test("die Statistik zählt mit", async ({ page }) => {
    // Bis zum 30.11.2026 hieß der Bereich "Ergebnisse".
    await zuStaffelpilot(page);
    await bereich(page, "Statistik").click();

    // Drei Ansichten; die Karten stehen vorn.
    // Aufs Wort, wie ein Mensch: Das Feld dahinter ist unsichtbar.
    await page
      .getByRole("radiogroup", { name: "Was gezählt wird" })
      .getByText("Befunde")
      .click();
    await expect(page.getByRole("list", { name: "Befunde im Überblick" })).toBeVisible();
    await expect(page.getByRole("list", { name: "Nach Schwere" })).toBeVisible();
  });
});

// ── Helfer ────────────────────────────────────────────────────────────────

async function anmelden(page: import("@playwright/test").Page): Promise<void> {
  await page.goto("/anmelden");
  await page.getByLabel("Benutzername").fill(VERWALTER.name);
  await page.getByLabel("Passwort").fill(VERWALTER.passwort);
  await page.getByRole("button", { name: "Anmelden" }).click();
  await expect(konto(page)).toBeVisible();
}

async function zuStaffelpilot(page: import("@playwright/test").Page): Promise<void> {
  await anmelden(page);
  await artefakt(page, "StaffelPilot").click();
  await expect(bereich(page, "Übersicht")).toBeVisible();
}

/** Klappt den ersten Bericht auf, der noch offene Befunde hat. */
async function ersterBerichtMitBefunden(
  page: import("@playwright/test").Page,
): Promise<void> {
  const liste = page.getByRole("list", { name: "Spielberichte" });
  await expect(liste).toBeVisible();

  const mitOffenen = liste.getByRole("button", { expanded: false }).filter({
    hasText: /offen/,
  });
  await mitOffenen.first().click();
  await expect(page.getByText(/Beispieldaten/).first()).toBeVisible();
}
