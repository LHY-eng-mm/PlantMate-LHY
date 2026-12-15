from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


SOURCE = Path(r"C:\Users\Administrator\AppData\Local\Temp\codex-clipboard-4d19e48c-1d37-440f-b326-8f96277c800e.png")
OUTPUT = Path(r"D:\BigCompetition\PlantMate\doc\image")

PLANTS = [
    "绿萝", "吊兰", "虎尾兰", "白掌", "龟背竹",
    "橡皮树", "琴叶榕", "发财树", "金钱树", "散尾葵",
    "袖珍椰子", "波士顿蕨", "铁线蕨", "竹芋", "孔雀竹芋",
    "红掌", "常春藤", "豆瓣绿", "网纹草", "芦荟",
    "玉树", "仙人球", "蟹爪兰", "长寿花", "蝴蝶兰",
    "文竹", "富贵竹", "龙血树", "秋海棠", "非洲堇",
]


def font(size: int) -> ImageFont.FreeTypeFont:
    candidates = [
        Path(r"C:\Windows\Fonts\simhei.ttf"),
        Path(r"C:\Windows\Fonts\msyhbd.ttc"),
    ]
    for path in candidates:
        if path.exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    source = Image.open(SOURCE).convert("RGB")
    # The supplied collage uses progressively shorter card rows rather than a
    # mathematically uniform grid. These edges follow its white separator bands.
    x_edges = [0, 207, 416, 616, 824, source.width]
    y_edges = [0, 296, 586, 840, 1081, 1315, source.height]

    for index, name in enumerate(PLANTS, start=1):
        row, col = divmod(index - 1, 5)
        card = source.crop((x_edges[col], y_edges[row], x_edges[col + 1], y_edges[row + 1]))

        # The supplied collage labels the butterfly orchid as 30; the database ID is 25.
        if index == 25:
            draw = ImageDraw.Draw(card)
            draw.rectangle((0, 0, 44, 43), fill=(249, 247, 255))
            draw.text((10, 8), "25", font=font(23), fill=(82, 43, 178))

        card.save(OUTPUT / f"plant-card-{index:02d}-{name}.png", optimize=True)


if __name__ == "__main__":
    main()
