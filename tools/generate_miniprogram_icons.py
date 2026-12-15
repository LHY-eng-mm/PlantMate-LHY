from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1] / "miniprogram" / "assets"
NAV = ROOT / "nav"
PLANTS = ROOT / "plants"
NAV.mkdir(parents=True, exist_ok=True)
PLANTS.mkdir(parents=True, exist_ok=True)


def icon(name: str, color: str, active: bool, kind: str):
    im = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = color if active else "#87958e"
    if active:
        d.ellipse((8, 8, 88, 88), fill="#e8f6ee")
    if kind == "home":
        d.polygon([(23, 46), (48, 23), (73, 46)], outline=c, width=7)
        d.rounded_rectangle((28, 44, 68, 73), radius=5, outline=c, width=7)
        d.rectangle((44, 57, 54, 73), fill=c)
    elif kind == "sparkle":
        d.polygon([(48, 16), (56, 39), (79, 48), (56, 56), (48, 80), (39, 56), (16, 48), (39, 39)], fill=c)
        d.ellipse((68, 18, 79, 29), fill="#f0ac37" if active else c)
    elif kind == "plant":
        d.rounded_rectangle((27, 60, 69, 78), radius=7, fill=c)
        d.line((48, 61, 48, 32), fill=c, width=6)
        d.ellipse((23, 25, 49, 48), fill=c)
        d.ellipse((47, 19, 73, 45), fill="#f0ac37" if active else c)
    else:
        d.ellipse((33, 20, 63, 50), outline=c, width=7)
        d.arc((22, 48, 74, 86), 185, 355, fill=c, width=8)
    im.save(NAV / f"{name}{'-active' if active else ''}.png")


for name, kind, color in [("home", "home", "#e89b2f"), ("sparkle", "sparkle", "#8c63c7"), ("plant", "plant", "#2f9a65"), ("profile", "profile", "#4188c7")]:
    icon(name, color, False, kind)
    icon(name, color, True, kind)

im = Image.new("RGB", (900, 650), "#e4f3e8")
d = ImageDraw.Draw(im)
d.ellipse((300, 90, 600, 470), fill="#4a9a63")
d.ellipse((170, 210, 470, 500), fill="#69b77c")
d.ellipse((430, 200, 750, 500), fill="#337f52")
d.polygon([(330, 430), (570, 430), (530, 620), (370, 620)], fill="#f0c98d")
im.save(PLANTS / "plant-default.png")
