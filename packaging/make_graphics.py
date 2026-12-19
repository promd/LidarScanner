"""Erzeugt Programmsymbol, Installer-Grafiken und die Animation für den Installer.

Aufruf (im Repo-Ordner):  python packaging/make_graphics.py      (braucht Pillow)
Ergebnis:
  packaging/lidar.ico, packaging/lidar.png        Programmsymbol
  packaging/wizard-large-*.bmp, wizard-small-*.bmp Assistent-Grafiken (100 % und 200 %)
  packaging/howto/frame-NNN.bmp, howto/frames.iss  Animierte Seite „So funktioniert's“
"""
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HIER = Path(__file__).resolve().parent
ROOT = HIER.parent

BG_TOP = (14, 26, 30)
BG_BOTTOM = (6, 9, 12)
AKZENT = (40, 224, 176)
HELL = (159, 245, 220)
TEXT = (232, 240, 244)
GEDAEMPFT = (138, 160, 173)
PUNKTE = [(244, 208, 63), (94, 224, 160), (255, 165, 58)]
ROT = (255, 90, 74)


def verlauf(size, oben, unten):
    w, h = size
    img = Image.new("RGB", size, oben)
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / max(1, h - 1)
        d.line([(0, y), (w, y)], fill=tuple(int(oben[i] + (unten[i] - oben[i]) * t) for i in range(3)))
    return img


def schrift(groesse, fett=True):
    for name in ("segoeuib.ttf" if fett else "segoeui.ttf", "arialbd.ttf" if fett else "arial.ttf"):
        try:
            return ImageFont.truetype(name, groesse)
        except OSError:
            continue
    return ImageFont.load_default()


def radar(s, winkel=-58, mit_rahmen=True):
    """Radarscheibe mit Strahl, Fächer und Punktwolke (Raum) in Größe s × s."""
    g = 1024
    img = Image.new("RGBA", (g, g), (0, 0, 0, 0))
    if mit_rahmen:
        maske = Image.new("L", (g, g), 0)
        ImageDraw.Draw(maske).rounded_rectangle([24, 24, g - 24, g - 24], radius=210, fill=255)
        img.paste(verlauf((g, g), BG_TOP, BG_BOTTOM).convert("RGBA"), (0, 0), maske)
    d = ImageDraw.Draw(img)
    c = g / 2
    for r, a in ((400, 150), (300, 70), (200, 70), (100, 70)):
        d.ellipse([c - r, c - r, c + r, c + r], outline=AKZENT + (a,), width=10 if r == 400 else 6)
    # Fächer
    facher = Image.new("RGBA", (g, g), (0, 0, 0, 0))
    fd = ImageDraw.Draw(facher)
    for i in range(24):
        a = int(120 * (1 - i / 24) ** 2)
        fd.pieslice([c - 400, c - 400, c + 400, c + 400], winkel - 2 - i * 2.2, winkel - i * 2.2 + 0.5,
                    fill=AKZENT + (a,))
    img.alpha_composite(facher)
    d = ImageDraw.Draw(img)
    w = math.radians(winkel)
    d.line([(c, c), (c + 400 * math.cos(w), c + 400 * math.sin(w))], fill=HELL + (255,), width=16)
    # Punktwolke: Raum
    glow = Image.new("RGBA", (g, g), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    punkte = []
    for i in range(12):
        punkte.append((c - 260 + i * 38, c - 180, PUNKTE[0 if i < 7 else 1]))
    for i in range(9):
        punkte.append((c - 260, c - 150 + i * 36, PUNKTE[0]))
    for i in range(11):
        punkte.append((c - 180 + i * 38, c + 220, PUNKTE[2 if i < 6 else 1]))
    for i in range(6):
        punkte.append((c + 240, c - 120 + i * 40, PUNKTE[1]))
    for x, y, col in punkte:
        gd.ellipse([x - 22, y - 22, x + 22, y + 22], fill=col + (90,))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(10)))
    d = ImageDraw.Draw(img)
    for x, y, col in punkte:
        d.ellipse([x - 12, y - 12, x + 12, y + 12], fill=col + (255,))
    for i in range(3):
        x, y = c + 330, c - 40 + i * 50
        d.line([(x - 14, y - 14), (x + 14, y + 14)], fill=ROT + (255,), width=10)
        d.line([(x - 14, y + 14), (x + 14, y - 14)], fill=ROT + (255,), width=10)
    d.polygon([(c, c - 30), (c + 26, c + 20), (c - 26, c + 20)], fill=AKZENT + (255,))
    return img.resize((s, s), Image.LANCZOS)


def assistent_gross(m):
    w, h = 164 * m, 314 * m
    img = verlauf((w, h), BG_TOP, BG_BOTTOM)
    d = ImageDraw.Draw(img)
    for k in range(5):  # Radarringe unten
        r = (30 + k * 24) * m
        d.ellipse([w / 2 - r, h * 0.9 - r, w / 2 + r, h * 0.9 + r], outline=(18, 60 + k * 6, 52 + k * 5),
                  width=max(1, m))
    ic = radar(120 * m)
    img.paste(ic, ((w - ic.width) // 2, 36 * m), ic)
    f = schrift(20 * m)
    tw = d.textlength("LidarScanner", font=f)
    d.text(((w - tw) / 2, 170 * m), "LidarScanner", font=f, fill=TEXT)
    f2 = schrift(11 * m, fett=False)
    for i, zeile in enumerate(("360°-Radar", "für den LDS-007")):
        tw = d.textlength(zeile, font=f2)
        d.text(((w - tw) / 2, (202 + i * 16) * m), zeile, font=f2, fill=AKZENT if i == 0 else GEDAEMPFT)
    return img


def assistent_klein(m):
    g = 55 * m
    img = Image.new("RGB", (g, g), (255, 255, 255))
    ic = radar(g - 4 * m)
    img.paste(ic, (2 * m, 2 * m), ic)
    return img


SCHRITTE = [
    ("1", "LDS007 suchen", "→ Verbinden"),
    ("2", "„Start“ drücken", "Motor läuft an"),
    ("3", "Dein Raum erscheint", "live als Radar"),
]


def howto_frames():
    """480 × 250 Bilder: echte Radar-Aufnahme links, Schritte rechts, nacheinander hervorgehoben."""
    quelle = Image.open(ROOT / "docs" / "images" / "echt_radar.gif")
    n_quelle = quelle.n_frames
    anzahl = 66
    je_schritt = anzahl // len(SCHRITTE)
    ziel = HIER / "howto"
    ziel.mkdir(exist_ok=True)
    for alt in ziel.glob("frame-*.bmp"):
        alt.unlink()
    f_nr, f_t, f_u = schrift(22), schrift(16), schrift(12, fett=False)
    for i in range(anzahl):
        quelle.seek(int(i * n_quelle / anzahl) % n_quelle)
        bild = quelle.convert("RGB")
        w, h = bild.size
        oben = 40  # Werkzeugleiste der Aufnahme abschneiden
        q = min(w, h - oben - 20)
        bild = bild.crop(((w - q) // 2, oben, (w - q) // 2 + q, oben + q)).resize((240, 240), Image.LANCZOS)
        img = verlauf((480, 250), BG_TOP, BG_BOTTOM)
        img.paste(bild, (5, 5))
        d = ImageDraw.Draw(img)
        aktiv = min(i // je_schritt, len(SCHRITTE) - 1)
        for k, (nr, titel, unter) in enumerate(SCHRITTE):
            y = 28 + k * 70
            an = k == aktiv
            fertig = k < aktiv
            rand = AKZENT if an else (40, 70, 70)
            d.rounded_rectangle([258, y - 6, 472, y + 54], radius=10, outline=rand, width=2,
                                fill=(16, 44, 40) if an else (12, 18, 22))
            d.ellipse([266, y + 6, 300, y + 40], fill=AKZENT if (an or fertig) else (30, 50, 54))
            if fertig:  # Haken gezeichnet, nicht jede Schrift hat das Zeichen
                d.line([(274, y + 23), (281, y + 31), (293, y + 15)], fill=(4, 20, 15), width=4, joint="curve")
            else:
                d.text((283, y + 23), nr, font=f_nr, fill=(4, 20, 15), anchor="mm")
            d.text((310, y + 4), titel, font=f_t, fill=TEXT if an else GEDAEMPFT)
            d.text((310, y + 28), unter, font=f_u, fill=AKZENT if an else (90, 110, 120))
        d.text((258, 232), "echte Messung mit dem LDS-007", font=schrift(10, fett=False), fill=(90, 110, 120))
        img.save(ziel / f"frame-{i:03d}.bmp")
    ends = ",".join(str((k + 1) * je_schritt - 1) for k in range(len(SCHRITTE)))
    (ziel / "frames.iss").write_text(f'#define FrameCount {anzahl}\n#define StepEnds "{ends}"\n', encoding="utf-8")
    return anzahl


def main():
    gross = radar(256)
    gross.save(HIER / "lidar.png")
    gross.save(HIER / "lidar.ico", sizes=[(16, 16), (20, 20), (24, 24), (32, 32), (40, 40), (48, 48), (64, 64),
                                          (128, 128), (256, 256)])
    for m, tag in ((1, "100"), (2, "200")):
        assistent_gross(m).save(HIER / f"wizard-large-{tag}.bmp")
        assistent_klein(m).save(HIER / f"wizard-small-{tag}.bmp")
    n = howto_frames()
    print(f"Grafiken erzeugt, {n} Animationsbilder.")


if __name__ == "__main__":
    main()
