import subprocess
import sys
from pathlib import Path
from PIL import Image

out_path = Path(sys.argv[1])
work_dir = Path(sys.argv[2])
work_dir.mkdir(parents=True, exist_ok=True)

# Retro 16x16 pixel-art hourglass palette
PALETTE = {
    ".": (0, 0, 0, 0),          # transparent
    "K": (20, 20, 24, 255),     # crisp dark outline
    "W": (245, 245, 248, 255),  # bright frame highlight
    "M": (188, 192, 200, 255),  # metallic cap midtone
    "D": (122, 128, 140, 255),  # cap shadow
    "G": (228, 240, 255, 235),  # glass interior
    "H": (255, 255, 255, 255),  # glass specular shine
    "S": (242, 169, 44, 255),   # warm retro golden sand
    "A": (204, 126, 20, 255),   # shaded sand
}

def make_hourglass_sprite(sand_step: int) -> Image.Image:
    grid = [
        list("..KKKKKKKKKKKK.."),
        list("..KWWWWWWWWWWK.."),
        list("..KMMMMMMMMMDK.."),
        list("...KGGGGGGGGK..."),
        list("...KGHGGGGGGK..."),
        list("....KGGGGGGK...."),
        list(".....KGGGGK....."),
        list("......KGGK......"),
        list("......KGGK......"),
        list(".....KGGGGK....."),
        list("....KGGGGGGK...."),
        list("...KGHGGGGGGK..."),
        list("...KGGGGGGGGK..."),
        list("..KMMMMMMMMMDK.."),
        list("..KDDDDDDDDDDK.."),
        list("..KKKKKKKKKKKK.."),
    ]

    def fill_row(r, c1, c2, ch="S", shade="A"):
        for c in range(c1, c2 + 1):
            grid[r][c] = shade if c == c2 else ch

    if sand_step <= 0:
        fill_row(4, 4, 11)
        fill_row(5, 5, 10)
        fill_row(6, 6, 9)
        fill_row(7, 7, 8)
    elif sand_step == 1:
        fill_row(4, 5, 10)
        fill_row(5, 5, 10)
        fill_row(6, 6, 9)
        fill_row(7, 7, 8)
    elif sand_step == 2:
        fill_row(5, 5, 10)
        fill_row(6, 6, 9)
        fill_row(7, 7, 8)
    elif sand_step == 3:
        fill_row(5, 6, 9)
        fill_row(6, 6, 9)
        fill_row(7, 7, 8)
    elif sand_step == 4:
        fill_row(6, 6, 9)
        fill_row(7, 7, 8)
    else:
        fill_row(7, 7, 8)

    if sand_step in (1, 2, 3, 4):
        grid[8][7] = "S"
        grid[9][8 if sand_step % 2 else 7] = "S"

    if sand_step == 1:
        fill_row(12, 6, 9)
    elif sand_step == 2:
        fill_row(11, 7, 8)
        fill_row(12, 5, 10)
    elif sand_step == 3:
        fill_row(11, 6, 9)
        fill_row(12, 4, 11)
    elif sand_step == 4:
        fill_row(10, 7, 8)
        fill_row(11, 5, 10)
        fill_row(12, 4, 11)
    elif sand_step >= 5:
        fill_row(10, 6, 9)
        fill_row(11, 4, 11)
        fill_row(12, 4, 11)

    img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    px = img.load()
    for y in range(16):
        for x in range(16):
            px[x, y] = PALETTE[grid[y][x]]
    return img

def render_frame(sprite: Image.Image, angle_deg: float, size: int) -> Image.Image:
    inner = max(16, int(round(size * 0.72)))
    scaled = sprite.resize((inner, inner), resample=Image.Resampling.NEAREST)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    off = (size - inner) // 2
    canvas.paste(scaled, (off, off), scaled)
    if angle_deg != 0:
        canvas = canvas.rotate(-angle_deg, resample=Image.Resampling.NEAREST, expand=False)
    return canvas

# 6 frames upright with sand trickling, then 6 frames rotating 180 deg clockwise
timeline = [
    (0, 0, 100),
    (1, 0, 95),
    (2, 0, 95),
    (3, 0, 95),
    (4, 0, 95),
    (5, 0, 110),
    (5, 30, 65),
    (5, 60, 65),
    (5, 90, 65),
    (5, 120, 65),
    (5, 150, 65),
    (0, 0, 75),
]

sizes = [24, 32, 48]
cfg_lines = []

for size in sizes:
    hotspot = size // 2
    for idx, (sand_step, angle, delay_ms) in enumerate(timeline):
        sprite = make_hourglass_sprite(sand_step)
        frame = render_frame(sprite, angle, size)
        png_path = work_dir / f"hourglass_{size}_{idx:02d}.png"
        frame.save(png_path)
        cfg_lines.append(f"{size} {hotspot} {hotspot} {png_path} {delay_ms}")

cfg_path = work_dir / "hourglass.cfg"
cfg_path.write_text("\n".join(cfg_lines) + "\n", encoding="utf-8")

subprocess.run(["xcursorgen", str(cfg_path), str(out_path)], check=True)
