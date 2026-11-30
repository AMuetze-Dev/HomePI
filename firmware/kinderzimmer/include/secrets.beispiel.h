#pragma once
// Vorlage. Kopieren nach include/secrets.h und ausfuellen:
//
//     cp include/secrets.beispiel.h include/secrets.h
//
// include/secrets.h ist in .gitignore und kommt nie ins Repo.

// WLAN, 2,4 GHz (der ESP32-S3 kann kein 5 GHz).
#define WLAN_NAME "MeinWLAN"
#define WLAN_PASSWORT "geheim"

// Adresse des Artefakts, genau so, wie die Website sie unter
// Kinderzimmer -> Geraete anzeigt, ohne Schraegstrich am Ende. Angehaengt
// wird /geraet/...
//   Pi im LAN:          "https://app.example.org/api/kinderzimmer"
//   Pi aus dem Internet: "https://<name>.ts.net/api/kinderzimmer"
//   Entwicklung am PC:  "http://192.168.178.20:18000/kinderzimmer"
#define PI_ADRESSE "https://app.example.org/api/kinderzimmer"

// Token des Geraets. Entsteht auf der Website unter Kinderzimmer -> Geraete
// und wird dort genau einmal angezeigt.
#define GERAET_TOKEN "hier-das-token-einfuegen"

// Schluessel fuer den Funk zum Elternpult: 32 Hexzeichen, auf beiden Geraeten
// gleich (firmware/elternpult/include/secrets.h). Erzeugen, z. B. in PowerShell:
//   -join (1..16 | % { '{0:x2}' -f (Get-Random -Max 256) })
// Fehlt er, bleibt der Funk zum Pult aus.
#define PULT_SCHLUESSEL "00000000000000000000000000000000"

// Optional: eigenes Wurzelzertifikat (PEM) statt Let's Encrypt.
// #define PI_CA_ZERTIFIKAT "-----BEGIN CERTIFICATE-----\n...\n-----END CERTIFICATE-----\n"
