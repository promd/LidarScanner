"""Sucht beim Start nach einer neuen Version auf GitHub (Releases) und installiert sie auf Wunsch.

Ein Release braucht einen Tag wie ``v1.2.0`` und als Anhang den Installer ``LidarScanner-Setup-1.2.0.exe``.
Ohne Internet oder ohne Release passiert einfach nichts.
"""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
import threading
import urllib.request

from version import __version__

REPO = "wikischwemler-ops/LidarScanner"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
KENNUNG = {"User-Agent": "LidarScanner-Update", "Accept": "application/vnd.github+json"}


def version_tupel(text: str) -> tuple[int, ...]:
    teile = []
    for t in text.strip().lstrip("vV").split("."):
        ziffern = "".join(c for c in t if c.isdigit())
        teile.append(int(ziffern) if ziffern else 0)
    return tuple(teile)


def auswerten(release: dict, jetzt: str = __version__) -> tuple[str, str] | None:
    """(Version, Download-Adresse des Installers), wenn das Release neuer ist als ``jetzt``."""
    tag = release.get("tag_name") or ""
    if not tag or release.get("draft") or release.get("prerelease"):
        return None
    if version_tupel(tag) <= version_tupel(jetzt):
        return None
    for anhang in release.get("assets", []):
        name = anhang.get("name", "")
        if name.lower().endswith(".exe") and "setup" in name.lower():
            return tag.lstrip("vV"), anhang.get("browser_download_url", "")
    return None


def pruefen(zeitlimit: float = 6.0) -> tuple[str, str] | None:
    try:
        with urllib.request.urlopen(urllib.request.Request(API, headers=KENNUNG), timeout=zeitlimit) as antwort:
            return auswerten(json.load(antwort))
    except Exception:  # noqa: BLE001 - kein Netz, Grenze erreicht: dann eben kein Hinweis
        return None


def im_hintergrund(ergebnis) -> None:
    """Prüft in einem Hintergrund-Thread und ruft ``ergebnis((version, url))`` nur bei einem Update auf."""
    def lauf() -> None:
        gefunden = pruefen()
        if gefunden:
            ergebnis(gefunden)
    threading.Thread(target=lauf, daemon=True).start()


def herunterladen(url: str) -> str | None:
    """Lädt den Installer in den Temp-Ordner. Gibt den Pfad zurück oder None."""
    if not url.startswith("https://"):
        return None
    try:
        ziel = os.path.join(tempfile.gettempdir(), os.path.basename(url.split("?")[0]) or "LidarScanner-Setup.exe")
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": KENNUNG["User-Agent"]}),
                                    timeout=60) as antwort, open(ziel, "wb") as fh:
            while block := antwort.read(1 << 16):
                fh.write(block)
        return ziel
    except Exception:  # noqa: BLE001
        return None


def installer_starten(pfad: str) -> bool:
    """Startet den Installer mit seinem normalen Assistenten (alle Seiten sichtbar)."""
    try:
        subprocess.Popen([pfad, "/CLOSEAPPLICATIONS"], close_fds=True)
        return True
    except Exception:  # noqa: BLE001
        return False
