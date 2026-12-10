import { ApiError } from "../../api/client";

interface Meldungen {
  fehler: (fehler: unknown) => void;
  /** Nach einem Fehler ist wieder alles gespeichert. */
  wiederGut: () => void;
}

/**
 * Speichert Mengen im Hintergrund, damit die Zahl unter dem Finger sofort
 * stimmt. Zügiges Tippen wird zu EINER Anfrage mit dem letzten Stand.
 *
 * Fällt die Verbindung aus, bleibt der Stand hier liegen und wird erneut
 * versucht. Lehnt das Backend ihn ab, ist er weg - ihn zu wiederholen änderte
 * nichts.
 */
export class Mengenpuffer {
  private offen = new Map<string, number>();
  private laufend: Promise<void> = Promise.resolve();
  private wecker: ReturnType<typeof setTimeout> | undefined;
  private gescheitert = false;

  constructor(
    private readonly senden: (id: string, menge: number) => Promise<void>,
    private readonly melden: Meldungen,
    private readonly frist = { ruhe: 400, nochmal: 4000 },
  ) {}

  merke(id: string, menge: number): void {
    this.offen.set(id, menge);
    this.weckeIn(this.frist.ruhe);
  }

  /** Ist etwas noch nicht gespeichert? */
  get wartet(): boolean {
    return this.offen.size > 0;
  }

  /** Alles jetzt speichern. Wirft, wenn etwas nicht ankam. */
  leeren(): Promise<void> {
    clearTimeout(this.wecker);
    const ergebnis = this.laufend.then(() => this.schicken());
    // Der nächste Durchgang wartet auf diesen, scheitert aber nicht an ihm.
    this.laufend = ergebnis.catch(() => undefined);
    return ergebnis;
  }

  /** Nebenbei speichern; ein Fehler wird gemeldet statt geworfen. */
  nebenbei(): void {
    void this.leeren().catch((e: unknown) => {
      this.melden.fehler(e);
      if (this.offen.size > 0) this.weckeIn(this.frist.nochmal);
    });
  }

  private weckeIn(ms: number): void {
    clearTimeout(this.wecker);
    this.wecker = setTimeout(() => this.nebenbei(), ms);
  }

  private async schicken(): Promise<void> {
    const stapel = [...this.offen];
    this.offen.clear();
    const ergebnisse = await Promise.allSettled(
      stapel.map(([id, menge]) => this.senden(id, menge)),
    );

    let erster: Error | undefined;
    ergebnisse.forEach((e, i) => {
      if (e.status === "fulfilled") return;
      erster ??= e.reason instanceof Error ? e.reason : new Error("Unbekannter Fehler");
      const abgelehnt =
        e.reason instanceof ApiError && e.reason.status >= 400 && e.reason.status < 500;
      const [id, menge] = stapel[i]!;
      // Inzwischen weitergezählt? Dann gilt der neuere Stand.
      if (!abgelehnt) {
        this.gescheitert = true;
        if (!this.offen.has(id)) this.offen.set(id, menge);
      }
    });

    if (erster !== undefined) throw erster;
    if (this.gescheitert) {
      this.gescheitert = false;
      this.melden.wiederGut();
    }
  }
}
