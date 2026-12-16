"""Configuration constants for docuparse."""

import os
from pathlib import Path
from typing import Final

from dotenv import find_dotenv, load_dotenv

# Look for .env in the current working directory (and its parents) first, so it
# is found when docuparse is installed as a package. Fall back to the lookup
# relative to this file for source checkouts. Existing values are not overridden.
load_dotenv(find_dotenv(usecwd=True))
load_dotenv()


def _env(name: str) -> str | None:
    """Return a stripped environment variable, or None if unset or blank."""
    value: str = os.environ.get(name, "").strip()
    return value or None


_FALSE_VALUES: Final[frozenset[str]] = frozenset({"0", "false", "no", "off"})
_TRUE_VALUES: Final[frozenset[str]] = frozenset({"", "1", "true", "yes", "on"})


def _parse_upload_enable(raw: str) -> bool:
    """Parse PAPERLESS_UPLOAD_ENABLE; unknown values count as enabled."""
    return raw.strip().lower() not in _FALSE_VALUES


def is_known_upload_enable(raw: str) -> bool:
    """Return whether a PAPERLESS_UPLOAD_ENABLE value is a recognized on/off value."""
    return raw.strip().lower() in _FALSE_VALUES | _TRUE_VALUES


# ==============================================================================
# MISC CONFIGURATION
# ==============================================================================

EXPORT_JSON_PATH: Final[Path] = Path().home() / "Downloads"

# ==============================================================================
# CLAUDE API CONFIGURATION
# ==============================================================================

CLAUDE_MODEL: Final[str] = "claude-opus-5-5"
CLAUDE_MAX_TOKENS: Final[int] = 16000

# ==============================================================================
# PAPERLESS-NGX API CONFIGURATION
# ==============================================================================

# Set PAPERLESS_UPLOAD_ENABLE=0 (in .env or the environment) to disable the upload.
# Unknown values are reported by paperless_setup.warn_if_unknown_upload_enable()
# at startup, not here, so importing config never prints.
PAPERLESS_UPLOAD_ENABLE_RAW: Final[str] = os.environ.get("PAPERLESS_UPLOAD_ENABLE", "1")
PAPERLESS_UPLOAD_ENABLE: Final[bool] = _parse_upload_enable(PAPERLESS_UPLOAD_ENABLE_RAW)
PAPERLESS_URL: Final[str | None] = _env("PAPERLESS_URL")
PAPERLESS_TOKEN: Final[str | None] = _env("PAPERLESS_API_TOKEN")
PAPERLESS_TOTAL_ID: Final[int] = 1

# ==============================================================================
# EXTRACTION PROMPT
# ==============================================================================

EXTRACTION_PROMPT: Final[str] = """Bitte extrahiere folgende Daten aus der Rechnung:
1. Name des Supermarkts, ohne Gewerbeform o.ä., also nur 'REWE' oder 'Edeka'.
2. Die Kategorie des Einkaufs. Zum Beispiel 'Lebensmittel',
'Restaurant' oder 'Elektronik'.
3. Datum ohne Uhrzeit im ISO-8601 Format.
4. Gesamtpreis.
5. Alle Artikel inklusive Preis, Artikel in korrekter deutschen
Groß- und Kleinschreibung.

Wenn der gleiche Artikel mehrfach gekauft wurde, dann schreibe
als Preis für den Artikel den zusammengerechneten Preis
und füge auch die Anzahl vor dem Artikelnamen hinzu
(z.B. '4x Semmel'), außer bei Pfand.
Wenn ein Artikel Pfand hat, addiere den dazugehörigen Pfand
zum Preis des Artikels.
Wenn ich bei einem Einkauf Pfand zurückgebe, behandle dies als
Negativzahl und fasse jeden zurückgegebenen Pfand unter einem
einzigen Eintrag 'Pfand' zusammen.
Schreibe das Gewicht bei zum Beispiel Gemüse oder Obst, hinten
an den Namen des dazugehörigen Gemüse oder Obstes.

Gebe mir die Daten im JSON-Format zurück, mit folgenden Namen
und Datentypen:
'store' (str), 'category' (str), 'date' (str),
'items' (list[dict[str, str | float]]), 'total' (float).
Die Keys für das 'items' dictionary sollen 'item_name' und 'item_price' heißen.
Die Values von 'item_name' sind strings und die values von 'item_price' sind floats.

Wenn es sich bei der PDF um keine Rechnung handelt, gebe 'error' zurück.
"""
