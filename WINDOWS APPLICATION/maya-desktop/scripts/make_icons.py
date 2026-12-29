"""Generate the Maya AI desktop icons (neon orb + letter M).

Run with the Windows app venv (has Pillow):
    .venv\\Scripts\\python.exe ..\\maya-desktop\\scripts\\make_icons.py
Writes into ``src-tauri/icons/`` next to this project.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

BASE = 1024
ROOT = Path(__file__).resolve().parent.parent
ICONS = ROOT / "src-tauri" / "icons"


def rounded_mask(size: int, radius: int) -> Image.Image:
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [24, 24, size - 24, size - 24], radius=radius, fill=255
    )
    return mask


def draw_polyline(layer: Image.Image, points: list[tuple[int, int]], color, width: int) -> None:
    draw = ImageDraw.Draw(layer)
    draw.line(points, fill=color, width=width, joint="curve")
    radius = width // 2
    for x, y in points:
        draw.ellipse([x - radius, y - radius, x + radius, y + radius], fill=color)


def build_icon() -> Image.Image:
    # Vertical navy gradient background
    gradient = Image.new("RGBA", (1, BASE))
    for y in range(BASE):
        t = y / (BASE - 1)
        r = int(8 + (4 - 8) * t)
        g = int(30 + (16 - 30) * t)
        b = int(58 + (34 - 58) * t)
        gradient.putpixel((0, y), (r, g, b, 255))
    background = gradient.resize((BASE, BASE))
    icon = Image.new("RGBA", (BASE, BASE), (0, 0, 0, 0))
    icon.paste(background, (0, 0), rounded_mask(BASE, 230))

    # Soft cyan / violet halo
    halo = Image.new("RGBA", (BASE, BASE), (0, 0, 0, 0))
    hd = ImageDraw.Draw(halo)
    hd.ellipse([120, 120, BASE - 120, BASE - 120], outline=(0, 229, 255, 120), width=110)
    hd.ellipse([210, 210, BASE - 210, BASE - 210], outline=(41, 121, 255, 110), width=60)
    halo = halo.filter(ImageFilter.GaussianBlur(64))
    icon = Image.alpha_composite(icon, Image.composite(halo, Image.new("RGBA", (BASE, BASE), (0, 0, 0, 0)), rounded_mask(BASE, 230)))

    # Crisp orbit ring
    ring = Image.new("RGBA", (BASE, BASE), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring)
    rd.ellipse([150, 150, BASE - 150, BASE - 150], outline=(0, 229, 255, 210), width=18)
    rd.ellipse([224, 224, BASE - 224, BASE - 224], outline=(255, 255, 255, 36), width=6)
    icon = Image.alpha_composite(icon, ring)

    # Letter M with glowing cyan aura
    points = [(345, 660), (345, 380), (512, 560), (679, 380), (679, 660)]
    glow = Image.new("RGBA", (BASE, BASE), (0, 0, 0, 0))
    draw_polyline(glow, points, (0, 229, 255, 210), 104)
    glow = glow.filter(ImageFilter.GaussianBlur(26))
    icon = Image.alpha_composite(icon, glow)

    letter = Image.new("RGBA", (BASE, BASE), (0, 0, 0, 0))
    draw_polyline(letter, points, (238, 250, 255, 255), 62)
    icon = Image.alpha_composite(icon, letter)

    # Bright top highlight on the M apex
    shine = Image.new("RGBA", (BASE, BASE), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shine)
    sd.ellipse([480, 500, 544, 560], fill=(0, 229, 255, 60))
    icon = Image.alpha_composite(icon, shine)

    return icon


def main() -> None:
    ICONS.mkdir(parents=True, exist_ok=True)
    master = build_icon()

    def save_png(name: str, size: int) -> None:
        resized = master.resize((size, size), Image.LANCZOS)
        resized.save(ICONS / name, format="PNG")

    save_png("32x32.png", 32)
    save_png("128x128.png", 128)
    save_png("128x128@2x.png", 256)
    save_png("256x256.png", 256)
    save_png("icon.png", 512)

    ico_base = master.resize((256, 256), Image.LANCZOS)
    ico_base.save(
        ICONS / "icon.ico",
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    print("Wrote icons to", ICONS)


if __name__ == "__main__":
    main()
