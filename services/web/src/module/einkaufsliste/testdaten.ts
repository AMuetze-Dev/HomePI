import type { Abruf, Angebot, Eintrag, Kettenwertung, Stand, Treffer } from "./api";

export const TAG = "2026-12-17";

export function eintrag(text: string, rest: Partial<Eintrag> = {}): Eintrag {
  return { id: `id-${text}`, text, anzahl: 1, erledigt: false, ...rest };
}

export function angebot(titel: string, rest: Partial<Angebot> = {}): Angebot {
  return {
    kette: "kaufland",
    titel,
    menge: "je 1 l",
    preis: 0.99,
    streichpreis: 1.49,
    streichpreis_art: "statt",
    grundpreis: 0.99,
    grundeinheit: "l",
    bedingung: null,
    gueltig_von: "2026-12-14",
    gueltig_bis: "2026-12-19",
    bild: null,
    link: null,
    ...rest,
  };
}

export function treffer(
  eintragText: string,
  a: Angebot,
  rest: Partial<Treffer> = {},
): Treffer {
  return {
    eintrag_id: `id-${eintragText}`,
    eintrag: eintragText,
    begriff: eintragText,
    anzahl: 1,
    angebot: a,
    ersparnis:
      a.streichpreis === null ? null : Math.round((a.streichpreis - a.preis) * 100) / 100,
    gemeldet: false,
    ...rest,
  };
}

export function wertung(
  kette: Kettenwertung["kette"],
  name: string,
  liste: Treffer[],
): Kettenwertung {
  const mit = liste.filter((t) => t.ersparnis !== null);
  return {
    kette,
    name,
    ersparnis: Math.round(mit.reduce((s, t) => s + (t.ersparnis ?? 0), 0) * 100) / 100,
    ohne_ersparnis: liste.length - mit.length,
    treffer: liste,
  };
}

export function abruf(
  kette: Abruf["kette"],
  name: string,
  rest: Partial<Abruf> = {},
): Abruf {
  return {
    kette,
    name,
    letzter_versuch: "2026-12-17T04:00:00Z",
    letzter_erfolg: "2026-12-17T04:00:00Z",
    anzahl: 300,
    fehler: null,
    ...rest,
  };
}

/** Eine Liste mit Milch und Bier, Kaufland vorn, Aldi dahinter, Penny daneben. */
export function stand(rest: Partial<Stand> = {}): Stand {
  const pils = angebot("RADEBERGER Pilsner", {
    preis: 9.99,
    streichpreis: 17.49,
    bedingung: "Kaufland Card",
  });
  const milchK = angebot("Weihenstephan H-Milch", { preis: 0.99, streichpreis: 1.59 });
  const milchA = angebot("Frische Milch", {
    kette: "aldi_nord",
    preis: 0.95,
    streichpreis: 1.49,
    link: "https://www.aldi-nord.de/produkt/milch.html",
  });
  const milchP = angebot("BÄRENMARKE Milch", {
    kette: "penny",
    preis: 1.39,
    streichpreis: null,
    streichpreis_art: null,
  });
  return {
    tag: TAG,
    eintraege: [eintrag("Milch", { anzahl: 2 }), eintrag("Bier"), eintrag("Nutella")],
    empfehlung: {
      tag: TAG,
      empfohlen: "kaufland",
      rangliste: [
        wertung("kaufland", "Kaufland", [
          treffer("Bier", pils),
          treffer("Milch", milchK),
        ]),
        wertung("aldi_nord", "Aldi Nord", [treffer("Milch", milchA)]),
      ],
      ohne_rangliste: [wertung("penny", "Penny", [treffer("Milch", milchP)])],
      ohne_treffer: ["Nutella"],
    },
    abrufe: [
      abruf("penny", "Penny"),
      abruf("aldi_nord", "Aldi Nord", {
        fehler: "https://www.aldi-nord.de/angebote.html: Antwort 503",
      }),
      abruf("kaufland", "Kaufland"),
      abruf("netto", "Netto", { letzter_erfolg: null, letzter_versuch: null, anzahl: 0 }),
    ],
    offene_meldungen: 0,
    ...rest,
  };
}
