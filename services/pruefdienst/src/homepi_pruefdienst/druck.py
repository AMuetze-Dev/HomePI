"""Aus einer Seite ein PDF — mit dem Chromium, das ohnehin im Abbild steckt.

Ein eigenes Playwright je Druck. Wer vorher DFBnet offen hatte, schließt es
zuerst: zwei synchrone Playwright in einem Faden vertragen sich nicht.

Nur mit echtem Browser prüfbar (`uv run pytest -m browser`).
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

#: So lange darf die Schrift (Jost, von Google) auf sich warten lassen. Ohne
#: sie druckt das Blatt in der Ersatzschrift; es fällt nicht aus.
SCHRIFT_MS = 8_000


def als_pdf(seite: str) -> bytes:
    """HTML hinein, PDF heraus. Format und Ränder stehen in der Seite selbst."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            blatt = browser.new_page()
            try:
                blatt.set_content(seite, wait_until="networkidle", timeout=SCHRIFT_MS)
                blatt.evaluate("() => document.fonts.ready.then(() => true)")
            except Exception:
                logger.warning("Die Schrift kam nicht, das Blatt druckt in der Ersatzschrift")
                blatt.evaluate("() => window.stop()")
            return bytes(blatt.pdf(prefer_css_page_size=True, print_background=True))
        finally:
            browser.close()
