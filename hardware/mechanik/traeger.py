"""
LidarScanner – Traegerplatte (3D-Druck), parametrisch.
Erzeugt: grundplatte.stl, lidar_turm.stl
Benoetigt: pip install manifold3d trimesh numpy

ALLE MASSE IN mm. Mit [MESSEN] markierte Werte sind Schaetzungen und
muessen am eigenen Board / Lidar nachgemessen werden.
"""
import numpy as np
import trimesh
from manifold3d import Manifold, CrossSection

# ---------------------------------------------------------------- Parameter
# Gewindeeinsaetze M3 (z. B. Ruthex M3 x 5,7): Bohrung 4,0 mm, Tiefe 6 mm
INSERT_D = 4.0
INSERT_DEPTH = 6.5
SCREW_CLEAR = 3.4          # Durchgang M3
SCREW_HEAD_D = 6.2         # Senkung fuer Zylinderkopf M3
SEG = 64

# ESP32-Traegerboard  [MESSEN]
ESP_HOLES = (58.0, 50.0)   # Lochabstand X, Y (Mitte zu Mitte)  [MESSEN]
ESP_BOARD = (66.0, 58.0)   # Board-Aussenmass, nur fuer Freiraum  [MESSEN]
ESP_STANDOFF_H = 8.0       # Hoehe ueber Platte (Platz fuer Loetstellen unten)
ESP_STANDOFF_D = 9.0

# Lidar LDS-007  [MESSEN]
LIDAR_HOLES = [(-42.5, -27.5), (42.5, -27.5), (-42.5, 27.5), (42.5, 27.5)]  # [MESSEN] Lochbild relativ zur Lidar-Mitte
LIDAR_FOOT = (100.0, 75.0)  # Aussenmass Unterseite  [MESSEN]
LIDAR_HEIGHT = 45.0         # Turmhoehe: Lidar liegt so hoch ueber der Grundplatte
CABLE_HOLE_D = 34.0         # Durchbruch in der Turmplatte fuer Kabel/Unterseite

# O-Ring-Daempfung: O-Ring 4 x 2 mm (Innen 4, Schnur 2, aussen 8)
ORING_OD = 8.0
ORING_SEAT_D = ORING_OD + 0.6
ORING_SEAT_DEPTH = 1.0      # O-Ring steht ~1 mm ueber, wird beim Anziehen gequetscht

# Grundplatte
PLATE = (190.0, 105.0)
PLATE_T = 4.0
CORNER_R = 6.0
FOOT_RECESS_D = 10.5        # Mulden fuer Gummifuesse (unten)
ESP_CENTER = (-52.0, 0.0)
LIDAR_CENTER = (42.0, 0.0)

# Lidar-Turm
TOWER_FLANGE_T = 4.0
TOWER_TOP_T = 5.0
TOWER_POST_D = 12.0
TOWER_FLANGE_HOLES = (70.0, 60.0)   # Schrauben Turm -> Grundplatte (Einsaetze in der Platte)
BOSS_H = 4.0                         # Verstaerkung der Platte unter Einsaetzen


# ---------------------------------------------------------------- Helfer
def rrect(w, h, r, t):
    cs = CrossSection.square([w - 2 * r, h - 2 * r], center=True).offset(r, CrossSection.JoinType.Round if hasattr(CrossSection, "JoinType") else 1, circular_segments=SEG) \
        if False else None
    # Rundes Rechteck ueber Minkowski aus Kreisen
    pts = []
    for cx, cy, a0 in ((w/2-r, h/2-r, 0), (-w/2+r, h/2-r, 90), (-w/2+r, -h/2+r, 180), (w/2-r, -h/2+r, 270)):
        for a in np.linspace(np.radians(a0), np.radians(a0 + 90), 12):
            pts.append((cx + r * np.cos(a), cy + r * np.sin(a)))
    return Manifold.extrude(CrossSection([pts]), t)


def cyl(d, h, x=0, y=0, z=0):
    return Manifold.cylinder(h, d / 2, d / 2, SEG).translate([x, y, z])


def box(w, d, h, x=0, y=0, z=0):
    return Manifold.cube([w, d, h], center=False).translate([x - w/2, y - d/2, z])


def rect_pts(cx, cy, sx, sy):
    return [(cx + i * sx / 2, cy + j * sy / 2) for i in (-1, 1) for j in (-1, 1)]


# ---------------------------------------------------------------- Grundplatte
def grundplatte():
    p = rrect(PLATE[0], PLATE[1], CORNER_R, PLATE_T)
    # ESP-Abstandshalter mit Einsatzbohrung
    for x, y in rect_pts(*ESP_CENTER, *ESP_HOLES):
        p += cyl(ESP_STANDOFF_D, PLATE_T + ESP_STANDOFF_H, x, y)
        p -= cyl(INSERT_D, INSERT_DEPTH + 0.01, x, y, PLATE_T + ESP_STANDOFF_H - INSERT_DEPTH)
    # Bosse fuer Turmbefestigung
    for x, y in rect_pts(*LIDAR_CENTER, *TOWER_FLANGE_HOLES):
        p += cyl(10.0, PLATE_T + BOSS_H, x, y)
        p -= cyl(INSERT_D, INSERT_DEPTH + 0.01, x, y, PLATE_T + BOSS_H - INSERT_DEPTH)
    # Gummifuss-Mulden unten
    for x, y in rect_pts(0, 0, PLATE[0] - 18, PLATE[1] - 18):
        p -= cyl(FOOT_RECESS_D, 1.2, x, y, -0.01)
    # Kabelschlitz zwischen ESP und Turm, Gewicht sparen
    p -= box(10, 40, PLATE_T + 1, -14, 0, -0.5)
    # Langloecher fuer Kabelbinder am Rand
    for y in (-PLATE[1]/2 + 7, PLATE[1]/2 - 7):
        p -= box(4, 2.5, PLATE_T + 1, ESP_CENTER[0], y, -0.5)
        p -= box(4, 2.5, PLATE_T + 1, ESP_CENTER[0] + 10, y, -0.5)
    return p


# ---------------------------------------------------------------- Lidar-Turm
def lidar_turm():
    fx, fy = TOWER_FLANGE_HOLES
    top_w, top_d = max(LIDAR_FOOT[0], fx + 14), max(LIDAR_FOOT[1], fy + 14)
    # Unterer Flansch
    t = rrect(fx + 16, fy + 16, 6, TOWER_FLANGE_T)
    t -= cyl(CABLE_HOLE_D + 10, TOWER_FLANGE_T + 1, 0, 0, -0.5)
    # Saeulen an den Flanschschrauben, mit Schraubenschacht von oben
    post_h = LIDAR_HEIGHT - BOSS_H - TOWER_TOP_T
    top_z = TOWER_FLANGE_T + post_h - TOWER_FLANGE_T
    for x, y in rect_pts(0, 0, fx, fy):
        t += cyl(TOWER_POST_D, LIDAR_HEIGHT - BOSS_H, x, y)
    # Obere Plattform
    z_top = LIDAR_HEIGHT - BOSS_H - TOWER_TOP_T
    t += rrect(top_w, top_d, 8, TOWER_TOP_T).translate([0, 0, z_top])
    # Diagonalstreben fuer Steifigkeit (Seitenwaende mit Fenster)
    wall_h = z_top - TOWER_FLANGE_T
    for sx in (-1, 1):
        w = box(3, fy, wall_h, sx * fx / 2, 0, TOWER_FLANGE_T)
        w -= box(5, fy - 22, wall_h - 12, sx * fx / 2, 0, TOWER_FLANGE_T + 6)
        t += w
    w = box(fx, 3, wall_h, 0, fy / 2, TOWER_FLANGE_T)
    w -= box(fx - 22, 5, wall_h - 12, 0, fy / 2, TOWER_FLANGE_T + 6)
    t += w
    # Vorderseite offen = Kabeldurchfuehrung
    # Kabeldurchbruch oben
    t -= cyl(CABLE_HOLE_D, TOWER_TOP_T + 2, 0, 0, z_top - 1)
    # Flanschschrauben: Durchgang + Kopfschacht von oben durch die Saeule
    for x, y in rect_pts(0, 0, fx, fy):
        t -= cyl(SCREW_CLEAR, LIDAR_HEIGHT, x, y, -0.5)
        t -= cyl(SCREW_HEAD_D + 0.4, LIDAR_HEIGHT, x, y, TOWER_FLANGE_T)
    # Lidar-Aufnahmen: Einsatz + O-Ring-Sitz, mit Verstaerkung unten
    for x, y in LIDAR_HOLES:
        t += cyl(12, TOWER_TOP_T + 6, x, y, z_top - 6)
    for x, y in LIDAR_HOLES:
        t -= cyl(INSERT_D, INSERT_DEPTH + 0.01, x, y, z_top + TOWER_TOP_T - INSERT_DEPTH)
        t -= cyl(SCREW_CLEAR, 20, x, y, z_top - 12)   # Schraube darf durchstehen
        t -= cyl(ORING_SEAT_D, ORING_SEAT_DEPTH + 0.01, x, y, z_top + TOWER_TOP_T - ORING_SEAT_DEPTH)
    return t


def export(m, fn):
    mesh = m.to_mesh()
    tm = trimesh.Trimesh(vertices=mesh.vert_properties[:, :3], faces=mesh.tri_verts)
    tm.export(fn)
    b = tm.bounds
    print(f"{fn}: {b[1][0]-b[0][0]:.1f} x {b[1][1]-b[0][1]:.1f} x {b[1][2]-b[0][2]:.1f} mm, "
          f"wasserdicht={tm.is_watertight}, Volumen {tm.volume/1000:.1f} cm3")
    return tm


if __name__ == "__main__":
    import sys, os
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
    a = export(grundplatte(), os.path.join(out, "grundplatte.stl"))
    b = export(lidar_turm(), os.path.join(out, "lidar_turm.stl"))
