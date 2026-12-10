# Artefakt „bestellungen"

Was es tut und was man wissen muss, steht in der [README](README.md). Die
Regeln (Schichten, Tests zuerst, nur Tokens) in der
[AGENTS.md der Wurzel](../../AGENTS.md), die Testebenen in
[docs/12-testen.md](../../docs/12-testen.md).

Wer die Oberfläche ändert, denkt an den, der sie bedient:

- kein Text unter `--text-xl`, kein Ziel unter `--raum-16`
- ein Tipp neben ein Fenster schließt es nicht
- was etwas wegnimmt, lässt sich rückgängig machen
- die Einführung (`Einfuehrung.tsx`) benutzt die echten Ansichten: Wer dort
  einen Knopf umbenennt, prüft ihre Schritte mit
