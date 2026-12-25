import {
  expect,
  test,
  type Browser,
  type BrowserContext,
  type Page,
} from "@playwright/test";

/**
 * Ein Spieleabend zu zweit ohne Konto: zwei Handys, jedes mit eigenen
 * Cookies, und der Fernseher als Tafel. Die Tests bauen aufeinander auf.
 *
 * Wer anfängt, lost der Server aus - die Tests fragen deshalb die Handys,
 * wer dran ist, statt es vorauszusetzen.
 */

/** Nur fürs Einrichten der frischen Testumgebung - nie eine echte Installation. */
const EINRICHTUNG_PASSWORT = "spiele-abend-pferd-batterie";

let aaron: Page;
let lisa: Page;
let tafel: Page;
const kontexte: BrowserContext[] = [];
let code = "";

async function geraet(browser: Browser, breite: number, hoehe: number): Promise<Page> {
  const kontext = await browser.newContext({
    viewport: { width: breite, height: hoehe },
  });
  kontexte.push(kontext);
  return kontext.newPage();
}

/** Das Handy, das gerade dran ist, und das andere. */
async function reihenfolge(): Promise<[Page, Page]> {
  // Zwei Seiten lassen sich nicht in einem Locator verbinden - also fragen,
  // bis eine von beiden es sagt.
  const wer = async () =>
    (await aaron.getByText("Du bist dran").isVisible())
      ? "aaron"
      : (await lisa.getByText("Du bist dran").isVisible())
        ? "lisa"
        : "";
  await expect.poll(wer).not.toBe("");
  return (await wer()) === "aaron" ? [aaron, lisa] : [lisa, aaron];
}

test.describe.configure({ mode: "serial" });

test.beforeAll(async ({ browser }) => {
  aaron = await geraet(browser, 375, 812);
  lisa = await geraet(browser, 375, 812);
  tafel = await geraet(browser, 1280, 720);
});

test.afterAll(async () => {
  for (const k of kontexte) await k.close();
});

test.describe("Ein Spieleabend", () => {
  test("die Installation wird eingerichtet", async ({ page }) => {
    // Eine frische Installation zeigt jedem die Ersteinrichtung - erst danach
    // sind die Spiele ohne Konto erreichbar.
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

  test("Aaron macht einen Tisch auf, die Tafel und Lisa kommen dazu", async () => {
    await aaron.goto("/modul/spiele/start");
    const neu = aaron.getByRole("form", { name: "Neuer Tisch" });
    await neu.getByLabel("Dein Name").fill("Aaron");
    await neu.getByRole("button", { name: "Tisch aufmachen" }).click();
    await expect(aaron.getByText("Warte auf deinen Mitspieler")).toBeVisible();
    code = new URL(aaron.url()).searchParams.get("code") ?? "";
    expect(code).toMatch(/^[A-Z0-9]{5}$/);

    await tafel.goto(`/modul/spiele/tafel?code=${code}`);
    await expect(tafel.getByText(code).first()).toBeVisible();

    await lisa.goto(`/modul/spiele/tisch?code=${code}`);
    const platz = lisa.getByRole("form", { name: "Platz nehmen" });
    await platz.getByLabel("Dein Name").fill("Lisa");
    await platz.getByRole("button", { name: "Platz nehmen" }).click();

    // Ohne Neuladen: der Weckkanal sagt Aaron und der Tafel Bescheid.
    await expect(aaron.getByRole("button", { name: /^Vier gewinnt/ })).toBeVisible();
    await expect(tafel.getByRole("list", { name: "Am Tisch" })).toContainText("Lisa");
  });

  test("eine Partie Vier gewinnt bis zum Sieg", async () => {
    await aaron.getByRole("button", { name: /^Vier gewinnt/ }).click();
    await expect(tafel.getByRole("group", { name: "Brett" })).toBeVisible();

    const [erster, zweiter] = await reihenfolge();
    for (let runde = 0; runde < 3; runde++) {
      await erster.getByRole("button", { name: "In Spalte 1 einwerfen" }).click();
      await expect(zweiter.getByText("Du bist dran")).toBeVisible();
      await zweiter.getByRole("button", { name: "In Spalte 2 einwerfen" }).click();
      await expect(erster.getByText("Du bist dran")).toBeVisible();
    }
    await erster.getByRole("button", { name: "In Spalte 1 einwerfen" }).click();

    await expect(erster.getByText("Du gewinnst!")).toBeVisible();
    const sieger = erster === aaron ? "Aaron" : "Lisa";
    await expect(zweiter.getByText(`${sieger} gewinnt`)).toBeVisible();
    await expect(tafel.getByText(`${sieger} gewinnt`)).toBeVisible();
  });

  test("danach Schach - die Tafel zeigt jeden Zug", async () => {
    await lisa.getByRole("button", { name: /^Schach/ }).click();
    await expect(tafel.getByRole("group", { name: "Schachbrett" })).toBeVisible();

    const [weiss, schwarz] = await reihenfolge();
    await expect(weiss.getByText("Du spielst Weiß")).toBeVisible();
    await expect(schwarz.getByText("Du spielst Schwarz")).toBeVisible();
    // Schwarz am Zug hat nichts anzutippen.
    await expect(
      schwarz.getByRole("button", { name: "e7: schwarzer Bauer" }),
    ).toBeDisabled();

    await weiss.getByRole("button", { name: "e2: weißer Bauer" }).click();
    await weiss.getByRole("button", { name: "e4", exact: true }).click();
    await expect(tafel.getByRole("list", { name: "Züge" })).toContainText("e2-e4");
    await expect(schwarz.getByText("Du bist dran")).toBeVisible();
    await expect(tafel.getByRole("img", { name: "e4: weißer Bauer" })).toBeVisible();
  });

  test("bei 375 px scrollt kein Handy seitwärts", async () => {
    for (const handy of [aaron, lisa]) {
      const breite = await handy.evaluate(() => document.documentElement.scrollWidth);
      expect(breite).toBeLessThanOrEqual(375);
    }
  });
});
