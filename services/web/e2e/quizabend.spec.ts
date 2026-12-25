import {
  expect,
  test,
  type Browser,
  type BrowserContext,
  type Page,
} from "@playwright/test";

import { BASIS_URL } from "./umgebung";

/**
 * Ein ganzer Quizabend ohne Konto - mit allem, was über Frage und Antwort
 * hinausgeht: Joker für alle und Joker zum Verdienen, Themenblöcke, die
 * umschaltbare Tafel, Reaktionen und die Urkunde als PDF.
 *
 * Vier Geräte, jedes mit eigenen Cookies: die Leitung (am Moderator-Cookie),
 * die Tafel am Beamer und zwei Handys. Die Tests bauen aufeinander auf.
 */

const QUIZ = {
  format: "homepi-quiz",
  version: 1,
  titel: "Probeabend",
  beschreibung: "",
  fragen: [
    {
      text: "Hauptstadt von Frankreich?",
      kategorie: "Erdkunde",
      punkte: 2,
      daten: { typ: "freitext", loesungen: ["Paris"] },
    },
    {
      text: "Hauptstadt von Italien?",
      kategorie: "Erdkunde",
      punkte: 2,
      daten: { typ: "freitext", loesungen: ["Rom"] },
    },
    {
      text: "Wer schrieb den Faust?",
      kategorie: "Literatur",
      punkte: 2,
      daten: { typ: "freitext", loesungen: ["Goethe"] },
    },
  ],
};

/** Nur fürs Einrichten der frischen Testumgebung - nie eine echte Installation. */
const EINRICHTUNG_PASSWORT = "probe-abend-pferd-batterie";

let leitung: Page;
let tafel: Page;
let anna: Page;
let ben: Page;
const kontexte: BrowserContext[] = [];
let rundeId = "";
let code = "";

async function geraet(browser: Browser, breite: number, hoehe: number): Promise<Page> {
  const kontext = await browser.newContext({
    viewport: { width: breite, height: hoehe },
  });
  kontexte.push(kontext);
  return kontext.newPage();
}

async function frage(nummer: number, antworten: [Page, string][]): Promise<void> {
  await leitung
    .getByRole("button", { name: new RegExp(`^Frage ${nummer} wählen`) })
    .click();
  await leitung.getByRole("button", { name: "Frage zeigen" }).click();
  for (const [handy, text] of antworten) {
    await handy.getByLabel("Deine Antwort").fill(text);
    await handy.getByRole("button", { name: "Antwort abgeben" }).click();
    await expect(handy.getByText("Abgegeben")).toBeVisible();
  }
  await leitung.getByRole("button", { name: "Auflösen" }).click();
}

test.describe.configure({ mode: "serial" });

test.beforeAll(async ({ browser }) => {
  leitung = await geraet(browser, 1440, 900);
  tafel = await geraet(browser, 1280, 720);
  anna = await geraet(browser, 375, 812);
  ben = await geraet(browser, 375, 812);
});

test.afterAll(async () => {
  for (const k of kontexte) await k.close();
});

test.describe("Ein Abend mit allem", () => {
  test("die Installation wird eingerichtet", async ({ page }) => {
    // Eine frische Installation zeigt jedem die Ersteinrichtung - erst danach
    // ist das Quiz ohne Konto erreichbar. Das Konto selbst braucht der Abend nicht.
    const token = process.env.E2E_EINRICHTUNGSTOKEN;
    expect(token, "E2E_EINRICHTUNGSTOKEN fehlt - siehe make e2e").toBeTruthy();
    await page.goto("/");
    await page.getByLabel("Einrichtungstoken").fill(token!);
    await page.getByLabel("Benutzername").fill("verwalter");
    await page.getByLabel("Passwort", { exact: true }).fill(EINRICHTUNG_PASSWORT);
    await page.getByLabel("Passwort wiederholen").fill(EINRICHTUNG_PASSWORT);
    await page.getByRole("button", { name: "Einrichten" }).click();
    await expect(page.getByRole("heading", { name: "Ersteinrichtung" })).toBeHidden();
  });

  test("die Leitung startet ohne Konto ein eigenes Quiz", async () => {
    await leitung.goto("/modul/quiz/leiten");
    const antwort = await leitung.request.post(`${BASIS_URL}/api/quiz/starten/eigenes`, {
      data: Buffer.from(JSON.stringify(QUIZ)),
      headers: { "Content-Type": "application/zip" },
    });
    expect(antwort.status()).toBe(201);
    const gestartet = (await antwort.json()) as { runde: { id: string; code: string } };
    rundeId = gestartet.runde.id;
    code = gestartet.runde.code;
    await leitung.goto(`/modul/quiz/leiten?runde=${rundeId}`);
    await expect(leitung.getByLabel(`Rundencode ${code}`)).toBeVisible();

    await tafel.goto(`/modul/quiz/tafel?code=${code}`);
    for (const [handy, name] of [
      [anna, "Anna"],
      [ben, "Ben"],
    ] as const) {
      await handy.goto(`/modul/quiz/spielen?code=${code}`);
      await handy.getByLabel("Dein Name").fill(name);
      await handy.getByRole("button", { name: "Mitspielen" }).click();
      await expect(handy.getByText("Gleich geht es los")).toBeVisible();
    }
  });

  test("Joker für alle und Joker zum Verdienen", async () => {
    await leitung.getByRole("button", { name: "Joker der Runde" }).click();
    const wahl = leitung.getByRole("dialog", { name: "Joker der Runde" });
    await wahl.getByRole("button", { name: "Keine" }).click();
    await wahl.getByRole("checkbox", { name: /^50:50/ }).check();
    await wahl.getByRole("checkbox", { name: /^Punkteklau/ }).check();
    await wahl
      .getByRole("combobox", { name: "Punkteklau: wie verteilen" })
      .selectOption("verdienen");
    await expect(wahl.getByText("1 für alle · 1 zu verdienen")).toBeVisible();
    await wahl.getByRole("button", { name: "Übernehmen" }).click();
    await expect(wahl).toBeHidden();

    await leitung.getByRole("button", { name: /^Frage 1 wählen/ }).click();
    await leitung.getByRole("button", { name: "Frage zeigen" }).click();
    await expect(anna.getByRole("button", { name: "Joker (1)" })).toBeVisible();

    // Anna hat sich etwas verdient: die Leitung schenkt ihr den Punkteklau.
    await leitung.getByRole("button", { name: /^Anna/ }).click();
    const dialog = leitung.getByRole("dialog", { name: "Anna" });
    await dialog.getByRole("combobox", { name: "Joker schenken" }).selectOption("klau");
    await dialog.getByRole("button", { name: "Schenken" }).click();
    await expect(dialog.getByRole("list", { name: "Geschenkte Joker" })).toContainText(
      "Punkteklau",
    );
    await dialog.press("Escape");

    await expect(anna.getByText(/Neuer Joker: Punkteklau/)).toBeVisible();
    await expect(anna.getByRole("button", { name: "Joker (2)" })).toBeVisible();
    await expect(ben.getByRole("button", { name: "Joker (1)" })).toBeVisible();

    for (const [handy, text] of [
      [anna, "Paris"],
      [ben, "Lyon"],
    ] as const) {
      await handy.getByLabel("Deine Antwort").fill(text);
      await handy.getByRole("button", { name: "Antwort abgeben" }).click();
      await expect(handy.getByText("Abgegeben")).toBeVisible();
    }
    await leitung.getByRole("button", { name: "Auflösen" }).click();
    await expect(anna.getByText("Richtig! +2")).toBeVisible();
  });

  test("ein Themenblock endet - Tafel und Leitung zeigen den Sieger", async () => {
    await frage(2, [
      [anna, "Rom"],
      [ben, "Rom"],
    ]);
    const ende = tafel.getByRole("status", { name: "Block Erdkunde geschafft" });
    await expect(ende).toContainText("Anna");
    await expect(ende).toContainText("+4");
    await expect(
      leitung.getByRole("region", { name: "Block Erdkunde geschafft" }),
    ).toContainText("Anna");
  });

  test("Reaktionen steigen auf der Tafel auf", async () => {
    await ben.getByRole("button", { name: "Applaus" }).click();
    await expect(tafel.getByTestId("reaktionen")).toContainText("👏");
    // Danach kurz Ruhe am Handy.
    await expect(ben.getByRole("button", { name: "Lachen" })).toBeDisabled();
  });

  test("die Leitung schaltet die Tafel auf Statistik und Blöcke", async () => {
    await leitung.getByRole("button", { name: "Tafelansicht wählen" }).click();
    const wahl = leitung.getByRole("dialog", { name: "Was zeigt die Tafel?" });
    await wahl.getByRole("radio", { name: /Statistik/ }).check();
    const statistik = tafel.getByRole("region", { name: "Statistik" });
    await expect(statistik).toContainText("75 %");
    await expect(statistik.getByRole("img", { name: /Punkteverlauf/ })).toBeVisible();

    await wahl.getByRole("radio", { name: /Blöcke/ }).check();
    await expect(tafel.getByRole("region", { name: "Block Erdkunde" })).toContainText(
      "Anna",
    );
    await expect(tafel.getByRole("region", { name: "Block Literatur" })).toContainText(
      "noch offen",
    );

    // Wer die Tafel selbst offen hat, schaltet dort zurück.
    await tafel.getByRole("tab", { name: "Live" }).click();
    await expect(tafel.getByRole("region", { name: "Block Erdkunde" })).toBeHidden();
    await wahl.getByRole("radio", { name: /Live/ }).check();
    await wahl.press("Escape");
  });

  test("am Ende: Bilanz am Handy und Urkunden als PDF", async () => {
    await frage(3, [[ben, "Goethe"]]);
    const antwort = await leitung.request.post(
      `${BASIS_URL}/api/quiz/leitung/${rundeId}/beenden`,
    );
    expect(antwort.ok()).toBe(true);

    const abend = anna.getByRole("region", { name: "Dein Abend" });
    await expect(abend).toContainText("Platz 1");
    await expect(abend).toContainText("2 von 3");
    const [download] = await Promise.all([
      anna.waitForEvent("download"),
      abend.getByRole("link", { name: /Urkunde als PDF/ }).click(),
    ]);
    expect(download.suggestedFilename()).toBe("Urkunde-Anna.pdf");
    const pfad = await download.path();
    const { readFile } = await import("node:fs/promises");
    expect((await readFile(pfad)).subarray(0, 5).toString()).toBe("%PDF-");

    await leitung.reload();
    await leitung.getByRole("button", { name: "Auswertung" }).click();
    const [alle] = await Promise.all([
      leitung.waitForEvent("download"),
      leitung.getByRole("link", { name: /Alle Urkunden/ }).click(),
    ]);
    expect(alle.suggestedFilename()).toBe(`Urkunden-${code}.pdf`);

    // Auch am Ende passt alles auf ein Handy, ohne quer zu scrollen.
    const breite = await anna.evaluate(() => [
      document.documentElement.scrollWidth,
      document.documentElement.clientWidth,
    ]);
    expect(breite[0]).toBeLessThanOrEqual(breite[1]!);
  });

  test("wer tippt und nicht abschickt, bekommt seine Punkte trotzdem", async () => {
    const antwort = await leitung.request.post(`${BASIS_URL}/api/quiz/starten/eigenes`, {
      data: Buffer.from(JSON.stringify({ ...QUIZ, titel: "Vergesslich" })),
      headers: { "Content-Type": "application/zip" },
    });
    expect(antwort.status()).toBe(201);
    const { runde } = (await antwort.json()) as { runde: { id: string; code: string } };
    await leitung.goto(`/modul/quiz/leiten?runde=${runde.id}`);
    await ben.goto(`/modul/quiz/spielen?code=${runde.code}`);
    await ben.getByLabel("Dein Name").fill("Oma");
    await ben.getByRole("button", { name: "Mitspielen" }).click();
    await expect(ben.getByText("Gleich geht es los")).toBeVisible();

    // In der Kopfleiste verirrt: Der Weg zurück braucht keinen Code.
    await ben.getByRole("link", { name: "Mitspielen" }).first().click();
    await ben.getByRole("button", { name: "Zurück ins Spiel" }).click();

    await leitung.getByRole("button", { name: /^Frage 1 wählen/ }).click();
    await leitung.getByRole("button", { name: "Frage zeigen" }).click();
    await ben.getByLabel("Deine Antwort").fill("paris.");
    await expect(ben.getByText(/zählt auch so/)).toBeVisible();
    await expect(leitung.getByText("0 / 1 Antworten")).toBeVisible();
    await leitung.getByRole("button", { name: "Sofort auflösen" }).click();
    await expect(ben.getByText("Richtig! +2")).toBeVisible();
  });

  test("die Tafel zeigt ein quadratisches Bild unverzerrt, der Lösungskreis sitzt", async () => {
    // Ein Bild ohne das Seitenverhältnis der Bühne: Früher zog die Tafel es auf
    // volle Breite, und der Kreis verdeckte ein Vielfaches seines Ziels.
    const bild = await leitung.evaluate(() => {
      const flaeche = document.createElement("canvas");
      flaeche.width = flaeche.height = 900;
      const stift = flaeche.getContext("2d")!;
      stift.fillStyle = "steelblue";
      stift.fillRect(0, 0, 900, 900);
      return flaeche.toDataURL("image/png");
    });
    const antwort = await leitung.request.post(`${BASIS_URL}/api/quiz/starten/eigenes`, {
      data: Buffer.from(
        JSON.stringify({
          title: "Bildprobe",
          questions: [
            {
              type: "hotspot",
              question: "Wo ist die Stelle?",
              points: 1,
              hotspotX: 30,
              hotspotY: 70,
              tolerance: 10,
              imageData: bild,
            },
          ],
        }),
      ),
      headers: { "Content-Type": "application/zip" },
    });
    expect(antwort.status()).toBe(201);
    const { runde } = (await antwort.json()) as { runde: { id: string; code: string } };
    await leitung.goto(`/modul/quiz/leiten?runde=${runde.id}`);
    await tafel.goto(`/modul/quiz/tafel?code=${runde.code}`);
    await leitung.getByRole("button", { name: /^Frage 1 wählen/ }).click();
    await leitung.getByRole("button", { name: "Frage zeigen" }).click();

    const img = tafel.getByRole("img", { name: "Bild zur Frage" });
    await expect
      .poll(() => img.evaluate((e: HTMLImageElement) => e.naturalWidth))
      .toBe(900);
    const mass = (await img.boundingBox())!;
    expect(mass.width / mass.height).toBeCloseTo(1, 1);
    expect(mass.height).toBeGreaterThan(200);

    await leitung.getByRole("button", { name: "Auflösen" }).click();
    const kreis = tafel.getByTestId("zielkreis");
    await expect(kreis).toBeVisible();
    const bildfeld = (await img.boundingBox())!;
    const k = (await kreis.boundingBox())!;
    expect((k.x + k.width / 2 - bildfeld.x) / bildfeld.width).toBeCloseTo(0.3, 1);
    expect((k.y + k.height / 2 - bildfeld.y) / bildfeld.height).toBeCloseTo(0.7, 1);
    expect(k.width / bildfeld.width).toBeCloseTo(0.2, 1);
    expect(k.height / bildfeld.height).toBeCloseTo(0.2, 1);
  });
});
