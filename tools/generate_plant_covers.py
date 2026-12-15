from pathlib import Path
import math
import random

from PIL import Image, ImageDraw, ImageFont
OUT = Path(__file__).resolve().parents[1] / "miniprogram" / "assets" / "plants"
OUT.mkdir(parents=True, exist_ok=True)
FONT_PATH = Path(r"C:\Windows\Fonts\msyh.ttc")
THEMES = {
    "forest": ("#DDF2E4", "#2D7951", "#79BA8D", "#F4D398"),
    "sunshine": ("#FFF2C9", "#568A4E", "#94C86A", "#F4B24E"),
    "ocean": ("#DFF3F5", "#28796E", "#71B8A8", "#E4C68B"),
    "peach": ("#FFE8DF", "#557F50", "#8FBE75", "#E8B17E"),
    "lavender": ("#F0E6F8", "#507A52", "#9CC17C", "#D9B98E"),
}
NAMES = ['绿萝','吊兰','虎尾兰','白掌','龟背竹','橡皮树','琴叶榕','发财树','金钱树','散尾葵','袖珍椰子','波士顿蕨','铁线蕨','竹芋','孔雀竹芋','红掌','常春藤','豆瓣绿','网纹草','芦荟','玉树','仙人球','蟹爪兰','长寿花','蝴蝶兰','文竹','富贵竹','龙血树','秋海棠','非洲堇']
FAMILIES = ['Araceae','Asparagaceae','Asparagaceae','Araceae','Araceae','Moraceae','Moraceae','Malvaceae','Araceae','Arecaceae','Arecaceae','Nephrolepidaceae','Pteridaceae','Marantaceae','Marantaceae','Araceae','Araliaceae','Piperaceae','Acanthaceae','Asphodelaceae','Crassulaceae','Cactaceae','Cactaceae','Crassulaceae','Orchidaceae','Asparagaceae','Asparagaceae','Asparagaceae','Begoniaceae','Gesneriaceae']


def font(size: int):
    return ImageFont.truetype(str(FONT_PATH), size) if FONT_PATH.exists() else ImageFont.load_default()


def leaf(draw: ImageDraw.ImageDraw, cx: float, cy: float, angle: float, length: float, width: float, color: str):
    points = []
    for side in (1, -1):
        for i in range(13):
            t = i / 12
            x = length * (t - .5)
            y = side * width * math.sin(math.pi * t)
            ca, sa = math.cos(angle), math.sin(angle)
            points.append((cx + x * ca - y * sa, cy + x * sa + y * ca))
    draw.polygon(points, fill=color)


def make_cover(plant_id: int, common_name: str, family_name: str):
    theme_code = ['forest','sunshine','ocean','peach','lavender'][(plant_id - 1) % 5]
    bg, dark, mid, pot = THEMES[theme_code]
    im = Image.new("RGB", (720, 480), bg)
    draw = ImageDraw.Draw(im)
    rng = random.Random(plant_id * 9173)
    draw.ellipse((500, -90, 800, 210), fill="#FFFFFF")
    draw.ellipse((-110, 300, 220, 620), fill="#FFFFFF")
    draw.rounded_rectangle((264, 330, 456, 454), radius=26, fill=pot)
    draw.polygon([(284, 342), (436, 342), (408, 462), (312, 462)], fill=pot)
    draw.line((360, 345, 360, 150), fill=dark, width=10)
    succulent = family_name in {"Cactaceae", "Crassulaceae", "Asphodelaceae"}
    palm = family_name == "Arecaceae"
    fern = plant_id in {12, 13, 14, 15, 19}
    count = 16 if succulent else 12 if palm or fern else 10
    for i in range(count):
        angle = (i / count) * math.tau + rng.uniform(-.18, .18)
        radius = rng.randint(65, 155)
        cx = 360 + math.cos(angle) * radius * (.75 if succulent else 1)
        cy = 275 + math.sin(angle) * radius * (.55 if succulent else .72)
        if succulent:
            draw.ellipse((cx-38, cy-22, cx+38, cy+22), fill=mid if i % 2 else dark)
        else:
            leaf(draw, cx, cy, angle, rng.randint(100, 175) if palm else rng.randint(80, 135), rng.randint(20, 38), mid if i % 3 else dark)
    draw.rounded_rectangle((24, 22, 242, 76), radius=24, fill="#FFFFFF")
    draw.text((45, 32), f"PLANT · {plant_id:02d}", font=font(24), fill=dark)
    name_box = draw.textbbox((0, 0), common_name, font=font(46))
    draw.rounded_rectangle((24, 374, 250 + name_box[2], 456), radius=20, fill="#FFFFFF")
    draw.text((45, 386), common_name, font=font(46), fill=dark)
    im.save(OUT / f"plant-{plant_id:02d}.jpg", "JPEG", quality=88, optimize=True)


for plant_id, (common_name, family_name) in enumerate(zip(NAMES, FAMILIES), 1):
    make_cover(plant_id, common_name, family_name)
print(f"generated {len(NAMES)} plant covers in {OUT}")
