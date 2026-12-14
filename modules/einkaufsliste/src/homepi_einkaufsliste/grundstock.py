"""Die Begriffe, mit denen eine frische Installation anfaengt.

Ein Verwalter pflegt sie danach in der Oberflaeche weiter. Was hier fehlt,
ist kein Fehler: ein Eintrag ohne Begriff wird als Freitext gesucht.

Ausschluesse fangen, was am Grundwort haengt, aber nicht gemeint ist -
"Scheuermilch" endet auf Milch. Was der Alltag darueber hinaus findet, meldet
man als falsch.
"""

from __future__ import annotations

from .dienst import Begriff

GRUNDSTOCK: tuple[Begriff, ...] = (
    Begriff(
        "Milch",
        ("Vollmilch", "H-Milch", "Frischmilch", "Weidemilch", "Landmilch", "fettarme Milch"),
        (
            "Buttermilch",
            "Scheuermilch",
            "Sonnenmilch",
            "Kokosmilch",
            "Kondensmilch",
            "Reinigungsmilch",
            "Körpermilch",
            "Kaffeemilch",
            "Schokolade",
        ),
    ),
    Begriff(
        "Butter",
        ("Süßrahmbutter", "Sauerrahmbutter", "Markenbutter"),
        ("Erdnussbutter", "Kakaobutter", "Sheabutter", "Körperbutter", "Kräuterbutter"),
    ),
    Begriff("Margarine", ("Halbfettmargarine",)),
    Begriff(
        "Bier",
        (
            "Pils",
            "Pilsner",
            "Weizen",
            "Weißbier",
            "Radler",
            "Export",
            "Lager",
            "Helles",
            "Bock",
            "Schwarzbier",
            "Kellerbier",
        ),
        ("Malzbier",),
    ),
    Begriff("Eier", ("Freilandeier", "Bodenhaltung"), ("Schokoeier", "Überraschungseier")),
    Begriff(
        "Käse",
        ("Gouda", "Emmentaler", "Edamer", "Butterkäse", "Mozzarella", "Camembert", "Bergkäse"),
        ("Käsekuchen", "Fleischkäse", "Leberkäse"),
    ),
    Begriff("Joghurt", ("Naturjoghurt", "Fruchtjoghurt", "Skyr")),
    Begriff("Quark", ("Magerquark", "Speisequark")),
    Begriff("Sahne", ("Schlagsahne", "Kochsahne"), ("Sahnetorte",)),
    Begriff("Brot", ("Toast", "Vollkornbrot", "Mischbrot"), ("Brotaufstrich",)),
    Begriff("Brötchen", ("Aufbackbrötchen", "Semmeln")),
    Begriff(
        "Kaffee",
        ("Kaffeepads", "Kaffeekapseln", "Röstkaffee", "Filterkaffee", "Espresso", "Kaffeebohnen"),
        ("Eiskaffee",),
    ),
    Begriff("Tee", ("Früchtetee", "Kräutertee", "Schwarztee", "Grüntee"), ("Eistee",)),
    Begriff("Nudeln", ("Spaghetti", "Penne", "Fusilli", "Pasta", "Teigwaren", "Tortellini")),
    Begriff("Reis", ("Basmatireis", "Langkornreis", "Jasminreis"), ("Milchreis", "Preis")),
    Begriff("Mehl", ("Weizenmehl", "Dinkelmehl")),
    Begriff("Zucker", ("Puderzucker", "Rohrzucker")),
    Begriff("Kartoffeln", ("Speisekartoffeln", "Drillinge"), ("Süßkartoffeln", "Kartoffelchips")),
    Begriff("Tomaten", ("Rispentomaten", "Cherrytomaten", "Rundtomaten", "Strauchtomaten")),
    Begriff("Gurke", ("Salatgurke",), ("Gewürzgurken", "Gewürzgurke")),
    Begriff("Äpfel", ("Apfel", "Tafeläpfel"), ("Granatapfel", "Granatäpfel")),
    Begriff("Bananen", ("Banane",)),
    Begriff("Zwiebeln", ("Zwiebel", "Speisezwiebeln", "Gemüsezwiebeln")),
    Begriff("Hackfleisch", ("Hack", "Gehacktes", "Rinderhackfleisch", "Schweinehack")),
    Begriff("Hähnchen", ("Hähnchenbrust", "Hähnchenschenkel", "Hähnchenbrustfilet")),
    Begriff("Aufschnitt", ("Salami", "Schinken", "Fleischwurst", "Leberwurst", "Mortadella")),
    Begriff("Schokolade", ("Tafelschokolade", "Vollmilchschokolade", "Zartbitterschokolade")),
    Begriff("Chips", ("Kartoffelchips", "Tortillachips")),
    Begriff(
        "Wasser",
        ("Mineralwasser", "Tafelwasser", "Sprudel"),
        ("Rosenwasser", "Kokoswasser", "Gesichtswasser"),
    ),
    Begriff("Saft", ("Orangensaft", "Apfelsaft", "Multivitaminsaft", "Direktsaft")),
    Begriff("Cola", ("Coca-Cola", "Pepsi")),
    Begriff("Öl", ("Sonnenblumenöl", "Rapsöl", "Olivenöl", "Speiseöl"), ("Babyöl", "Motoröl")),
    Begriff("Toilettenpapier", ("Klopapier", "WC-Papier")),
    Begriff("Küchenrolle", ("Küchentücher",)),
    Begriff("Waschmittel", ("Vollwaschmittel", "Colorwaschmittel", "Flüssigwaschmittel")),
    Begriff("Spülmittel", ("Handspülmittel",)),
    Begriff("Zahnpasta", ("Zahncreme",)),
    Begriff("Duschgel", ("Duschbad",)),
)
