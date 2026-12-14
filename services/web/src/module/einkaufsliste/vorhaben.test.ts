import { describe, expect, it } from "vitest";

import { eintrag, stand } from "./testdaten";
import { istLeer, keinVorhaben, mitVorhaben } from "./vorhaben";

const texte = (s: ReturnType<typeof stand>) =>
  s.eintraege.map((e) => `${e.text}:${e.anzahl}`);

describe("Vorhaben über dem Stand", () => {
  it("ohne Vorhaben bleibt der Stand derselbe", () => {
    const s = stand();
    expect(istLeer(keinVorhaben())).toBe(true);
    expect(mitVorhaben(s, keinVorhaben())).toBe(s);
  });

  it("setzt die Anzahl, blendet Entferntes aus und haengt Neues an", () => {
    const v = {
      ...keinVorhaben(),
      anzahl: { "id-Bier": 6 },
      entfernt: ["id-Nutella"],
      neu: [eintrag("Butter")],
    };

    expect(texte(mitVorhaben(stand(), v))).toEqual(["Milch:2", "Bier:6", "Butter:1"]);
  });

  it("zeigt Neues nicht doppelt, wenn der Server es schon hat", () => {
    const v = { ...keinVorhaben(), neu: [eintrag("Bier")] };

    expect(texte(mitVorhaben(stand(), v))).toEqual(["Milch:2", "Bier:1", "Nutella:1"]);
  });

  it("blendet Erledigte aus, sobald sie entfernt werden sollen", () => {
    const s = stand({
      eintraege: [eintrag("Milch", { erledigt: true }), eintrag("Bier")],
    });

    const v = { ...keinVorhaben(), erledigteWeg: true };

    expect(texte(mitVorhaben(s, v))).toEqual(["Bier:1"]);
  });
});
