import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";

import "./styles/index.css";

import { App } from "./App";
import { wendeDarstellungAn } from "./huelle/darstellung";
import { richteFernseherEin } from "./huelle/fernseher";
import { vorladenFuerPfad } from "./module/register";

// Vor dem ersten Rendern, nicht in einem Effekt: Sonst zeigt die Seite
// einen Wimpernschlag lang das Thema des Systems, bevor sie auf die Wahl
// des Benutzers umspringt.
wendeDarstellungAn();
richteFernseherEin();

// Die Oberflaeche des aufgerufenen Moduls jetzt schon holen - parallel zu
// Anmeldung und Artefaktliste statt danach. Wer einen Quiz-Link oeffnet,
// spart damit im Mobilnetz eine ganze Kette von Rundreisen.
vorladenFuerPfad(window.location.pathname);

const root = document.getElementById("root");
if (!root) throw new Error("#root fehlt in index.html");

createRoot(root).render(
  <StrictMode>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </StrictMode>,
);
