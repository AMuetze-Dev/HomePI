/** Einstieg der Kompatibilitätsfassung (`vite build --mode kompat`).
 *
 * Die Reihenfolge ist der Zweck: erst nachrüsten, was dem Browser fehlt,
 * dann dieselbe Anwendung wie überall. */
import "core-js/stable";
import "./nachruesten";
import "./layout";
import "../main";
