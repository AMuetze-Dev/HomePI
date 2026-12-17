#include "symbole.h"

#include <cmath>

#include "pultfunk.h"

namespace sym {

namespace {

// uint32_t heisst fuer LovyanGFX: RGB888. Das Bild rechnet selbst um.
constexpr Farben FARBEN = {
    0xFBF7F2, 0xFFFFFF, 0xECE3D8, 0xEAE2D8, 0xF5F0EA, 0xCFE6F3,  // grund .. sockel
    0xF2A7BC, 0xE88BA5, 0xFCE6EC, 0x93CBE8, 0x74B6DA, 0xE3F2FA,  // rosa, blau
    0xF5D88A, 0xFDF3D6, 0xA8DCC4, 0xE4F5EC,                      // stern, minze
    0x4A4458, 0xA39CAE, 0x7CC9A0, 0xE98A8A,                      // text .. schlecht
};

constexpr float PI_F = 3.14159265f;

int rd(float v) {
    return static_cast<int>(std::lround(v));
}

void blase(LGFX_Sprite& b, int x, int y, int r, uint32_t farbe) {
    int w = rd(r * 1.9f), h = rd(r * 1.4f);
    b.fillSmoothRoundRect(x - w / 2, y - rd(r * 0.85f), w, h, rd(r * 0.6f), farbe);
    // Zipfel unten links
    b.fillTriangle(x - rd(r * 0.55f), y + rd(r * 0.4f), x - rd(r * 0.05f), y + rd(r * 0.4f),
                   x - rd(r * 0.7f), y + rd(r * 0.95f), farbe);
}

}  // namespace

void farben_setzen(LGFX_Sprite&) {}

const Farben& f() {
    return FARBEN;
}

void stern(LGFX_Sprite& b, int x, int y, int ra, int ri, uint32_t farbe) {
    int px[10], py[10];
    for (int i = 0; i < 10; ++i) {
        float w = -PI_F / 2 + i * PI_F / 5;
        float r = i % 2 == 0 ? ra : ri;
        px[i] = x + rd(std::cos(w) * r);
        py[i] = y + rd(std::sin(w) * r);
    }
    for (int i = 0; i < 10; ++i) {
        int j = (i + 1) % 10;
        b.fillTriangle(x, y, px[i], py[i], px[j], py[j], farbe);
    }
    // Kanten glaetten
    for (int i = 0; i < 10; ++i) {
        int j = (i + 1) % 10;
        b.drawWideLine(px[i], py[i], px[j], py[j], 0.6f, farbe);
    }
}

void note(LGFX_Sprite& b, int x, int y, int r, uint32_t farbe) {
    int kx = x - rd(r * 0.25f), ky = y + rd(r * 0.5f);
    b.fillEllipse(kx, ky, rd(r * 0.42f), rd(r * 0.32f), farbe);
    int hx = kx + rd(r * 0.34f);
    b.drawWideLine(hx, ky, hx, y - rd(r * 0.8f), r * 0.1f + 0.5f, farbe);
    b.drawWideLine(hx, y - rd(r * 0.8f), hx + rd(r * 0.55f), y - rd(r * 0.35f), r * 0.1f + 0.5f, farbe);
}

void stimme(LGFX_Sprite& b, int x, int y, int r, uint32_t farbe) {
    blase(b, x, y, r, farbe);
}

void schloss(LGFX_Sprite& b, int x, int y, int r, uint32_t farbe) {
    int w = rd(r * 1.25f), h = rd(r * 0.95f);
    b.fillArc(x, y - rd(r * 0.1f), rd(r * 0.38f), rd(r * 0.58f), 180, 360, farbe);
    b.fillRect(x - rd(r * 0.58f), y - rd(r * 0.12f), rd(r * 0.2f), rd(r * 0.2f), farbe);
    b.fillRect(x + rd(r * 0.38f), y - rd(r * 0.12f), rd(r * 0.2f), rd(r * 0.2f), farbe);
    b.fillSmoothRoundRect(x - w / 2, y, w, h, rd(r * 0.2f), farbe);
}

void lupe(LGFX_Sprite& b, int x, int y, int r, uint32_t farbe) {
    int gx = x - rd(r * 0.18f), gy = y - rd(r * 0.18f);
    b.fillArc(gx, gy, rd(r * 0.42f), rd(r * 0.66f), 0, 360, farbe);
    b.drawWideLine(gx + rd(r * 0.5f), gy + rd(r * 0.5f), x + rd(r * 0.82f), y + rd(r * 0.82f),
                   r * 0.14f + 0.6f, farbe);
}

void plaettchen(LGFX_Sprite& b, int x, int y, int r, uint32_t rand, uint32_t innen) {
    int e = rd(r * 0.32f);
    b.fillSmoothRoundRect(x - r, y - r, 2 * r, 2 * r, e, rand);
    int d = r < 8 ? 1 : 2;
    b.fillSmoothRoundRect(x - r + d, y - r + d, 2 * (r - d), 2 * (r - d), e - d / 2, innen);
}

void leer(LGFX_Sprite& b, int x, int y, int r, uint32_t farbe) {
    b.fillArc(x, y, rd(r * 0.35f), rd(r * 0.5f), 0, 360, farbe);
}

void haken(LGFX_Sprite& b, int x, int y, int r, uint32_t farbe) {
    float d = r * 0.14f + 0.6f;
    b.drawWideLine(x - rd(r * 0.55f), y, x - rd(r * 0.15f), y + rd(r * 0.42f), d, farbe);
    b.drawWideLine(x - rd(r * 0.15f), y + rd(r * 0.42f), x + rd(r * 0.6f), y - rd(r * 0.45f), d, farbe);
}

void abspielen(LGFX_Sprite& b, int x, int y, int r, uint32_t farbe) {
    b.fillTriangle(x - rd(r * 0.35f), y - rd(r * 0.55f), x - rd(r * 0.35f), y + rd(r * 0.55f),
                   x + rd(r * 0.6f), y, farbe);
}

void lautsprecher(LGFX_Sprite& b, int x, int y, int r, uint32_t farbe, bool stumm) {
    int lx = x - rd(r * 0.6f);
    b.fillRect(lx, y - rd(r * 0.25f), rd(r * 0.35f), rd(r * 0.5f) + 1, farbe);
    b.fillTriangle(lx + rd(r * 0.2f), y, x + rd(r * 0.15f), y - rd(r * 0.7f), x + rd(r * 0.15f),
                   y + rd(r * 0.7f), farbe);
    if (stumm) {
        b.drawWideLine(x + rd(r * 0.4f), y - rd(r * 0.3f), x + rd(r * 0.9f), y + rd(r * 0.3f), 1.2f, farbe);
        b.drawWideLine(x + rd(r * 0.4f), y + rd(r * 0.3f), x + rd(r * 0.9f), y - rd(r * 0.3f), 1.2f, farbe);
    } else {
        b.fillArc(x + rd(r * 0.1f), y, rd(r * 0.45f), rd(r * 0.58f), -45, 45, farbe);
        b.fillArc(x + rd(r * 0.1f), y, rd(r * 0.78f), rd(r * 0.91f), -45, 45, farbe);
    }
}

void sonne(LGFX_Sprite& b, int x, int y, int r, uint32_t farbe, bool aus) {
    if (aus)
        b.fillArc(x, y, rd(r * 0.3f), rd(r * 0.42f), 0, 360, farbe);
    else
        b.fillSmoothCircle(x, y, rd(r * 0.42f), farbe);
    for (int i = 0; i < 8; ++i) {
        float w = i * PI_F / 4;
        int x0 = x + rd(std::cos(w) * r * 0.62f), y0 = y + rd(std::sin(w) * r * 0.62f);
        int x1 = x + rd(std::cos(w) * r * 0.9f), y1 = y + rd(std::sin(w) * r * 0.9f);
        b.drawWideLine(x0, y0, x1, y1, 1.1f, farbe);
    }
}

void mond(LGFX_Sprite& b, int x, int y, int r, uint32_t farbe, uint32_t grund) {
    b.fillSmoothCircle(x, y, rd(r * 0.75f), farbe);
    b.fillSmoothCircle(x + rd(r * 0.38f), y - rd(r * 0.28f), rd(r * 0.62f), grund);
}

void zurueck(LGFX_Sprite& b, int x, int y, int r, uint32_t farbe) {
    b.drawWideLine(x + rd(r * 0.25f), y - rd(r * 0.55f), x - rd(r * 0.3f), y, 1.6f, farbe);
    b.drawWideLine(x - rd(r * 0.3f), y, x + rd(r * 0.25f), y + rd(r * 0.55f), 1.6f, farbe);
}

void pfeil(LGFX_Sprite& b, int x, int y, int r, uint32_t farbe, bool hoch) {
    int s = hoch ? -1 : 1;
    b.drawWideLine(x - rd(r * 0.55f), y - s * rd(r * 0.25f), x, y + s * rd(r * 0.3f), 1.6f, farbe);
    b.drawWideLine(x, y + s * rd(r * 0.3f), x + rd(r * 0.55f), y - s * rd(r * 0.25f), 1.6f, farbe);
}

void info(LGFX_Sprite& b, int x, int y, int r, uint32_t farbe) {
    b.fillSmoothCircle(x, y - rd(r * 0.45f), rd(r * 0.13f) + 1, farbe);
    b.fillSmoothRoundRect(x - rd(r * 0.12f) - 1, y - rd(r * 0.18f), rd(r * 0.24f) + 2, rd(r * 0.7f),
                          2, farbe);
}

void spiel(LGFX_Sprite& b, uint8_t s, int x, int y, int r, uint32_t farbe) {
    const Farben& c = FARBEN;
    switch (s) {
        case pf::SPIEL_LICHT_UND_KLANG:
            stern(b, x, y, r, rd(r * 0.45f), farbe);
            break;
        case pf::SPIEL_STIMMEN:
            blase(b, x, y + rd(r * 0.1f), r, farbe);
            break;
        case pf::SPIEL_KUCKUCK: {
            // Ein Auge, das hervorschaut.
            b.fillEllipse(x, y, r, rd(r * 0.6f), farbe);
            b.fillEllipse(x, y, rd(r * 0.78f), rd(r * 0.42f), c.karte);
            b.fillSmoothCircle(x + rd(r * 0.12f), y, rd(r * 0.32f), farbe);
            break;
        }
        case pf::SPIEL_FINDEN:
            lupe(b, x, y, r, farbe);
            break;
        case pf::SPIEL_TIERLAUTE: {
            // Pfote: Ballen und vier Zehen.
            b.fillEllipse(x, y + rd(r * 0.35f), rd(r * 0.5f), rd(r * 0.4f), farbe);
            const float zx[] = {-0.72f, -0.27f, 0.27f, 0.72f};
            const float zy[] = {-0.05f, -0.5f, -0.5f, -0.05f};
            for (int i = 0; i < 4; ++i)
                b.fillSmoothCircle(x + rd(r * zx[i]), y + rd(r * zy[i]), rd(r * 0.22f), farbe);
            break;
        }
        default: {
            // Alle: vier Punkte in den Farben der Box.
            int d = rd(r * 0.42f), p = rd(r * 0.3f);
            b.fillSmoothCircle(x - d, y - d, p, c.rosa);
            b.fillSmoothCircle(x + d, y - d, p, c.blau);
            b.fillSmoothCircle(x - d, y + d, p, c.stern);
            b.fillSmoothCircle(x + d, y + d, p, c.minze);
            break;
        }
    }
}

void karte(LGFX_Sprite& b, int x, int y, int w, int h, int r, uint32_t farbe) {
    b.fillSmoothRoundRect(x, y + 2, w, h, r, FARBEN.schatten);
    b.fillSmoothRoundRect(x, y, w, h, r, farbe);
}

void kappe(LGFX_Sprite& b, int x, int y, int r, bool rosa, bool blass) {
    const Farben& c = FARBEN;
    uint32_t ring = rosa ? c.rosa_ring : c.blau_ring;
    uint32_t farbe = rosa ? c.rosa : c.blau;
    uint32_t hell = rosa ? c.rosa_hell : c.blau_hell;
    if (blass) {
        b.fillSmoothCircle(x, y, r, hell);
        return;
    }
    b.fillSmoothCircle(x, y + 2, r, ring);
    b.fillSmoothCircle(x, y, r, farbe);
    b.fillSmoothCircle(x - rd(r * 0.38f), y - rd(r * 0.42f), rd(r * 0.2f), hell);
}

}  // namespace sym
