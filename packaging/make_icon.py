"""Erzeugt packaging/lidar.ico (Radar-Symbol)."""
import math, os
from PIL import Image, ImageDraw
S = 256
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.ellipse((8, 8, S-8, S-8), fill=(16, 24, 32, 255), outline=(0, 200, 160, 255), width=10)
for r in (80, 45):
    d.ellipse((S/2-r, S/2-r, S/2+r, S/2+r), outline=(0, 120, 100, 255), width=5)
d.pieslice((20, 20, S-20, S-20), -60, -20, fill=(0, 230, 180, 140))
a = math.radians(-20)
d.line((S/2, S/2, S/2 + 108*math.cos(a), S/2 + 108*math.sin(a)), fill=(0, 255, 200, 255), width=8)
for ang, rad in ((200, 70), (120, 95), (40, 55), (300, 90)):
    x = S/2 + rad*math.cos(math.radians(ang)); y = S/2 + rad*math.sin(math.radians(ang))
    d.ellipse((x-9, y-9, x+9, y+9), fill=(255, 90, 60, 255))
img.save(os.path.join(os.path.dirname(__file__), "lidar.ico"), sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
