# Generates all pixel-art images for the game (needs: pip install pillow numpy)
# Run from anywhere:  python make_images.py
import os
import random
import numpy as np
from PIL import Image

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "images")
os.makedirs(OUT, exist_ok=True)


def sprite(rows, palette, scale):
    h, w = len(rows), len(rows[0])
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    for y, row in enumerate(rows):
        assert len(row) == w, f"row {y} has {len(row)} chars, expected {w}"
        for x, ch in enumerate(row):
            if ch != ".":
                px[x, y] = palette[ch] + (255,)
    return img.resize((w * scale, h * scale), Image.NEAREST)


# ---------------------------------------------------------------- knight
KNIGHT = [
    ".......PP.......",
    "......PPPP....W.",
    ".....KKKKKK...W.",
    "....KHHHHHHK..W.",
    "....KHVVVVHK..W.",
    "....KHVVVVHK..W.",
    "....KHHHHHHK..W.",
    ".....KKKKKK...W.",
    ".KKKKKBBBBKK.GGG",
    "KssssKBbBBKKKGK.",
    "KsSSsKBBBBKK.K..",
    "KsSSsKBbBBK.....",
    ".KsssKLLLLK.....",
    "..KKK.KLKLK.....",
    ".....KLLKLLK....",
    ".....KKKKKKK....",
]
KPAL = {
    "K": (22, 16, 36), "H": (196, 206, 222), "V": (28, 28, 48), "P": (225, 55, 65),
    "B": (112, 128, 166), "b": (82, 94, 130), "S": (52, 104, 208), "s": (236, 192, 64),
    "L": (72, 82, 112), "W": (236, 242, 252), "G": (236, 192, 64),
}
knight = sprite(KNIGHT, KPAL, 3)
knight.save(os.path.join(OUT, "knight.png"))
knight.transpose(Image.FLIP_LEFT_RIGHT).save(os.path.join(OUT, "knight_left.png"))

# ---------------------------------------------------------------- gems
GEM = [
    "...KKKK...",
    "..KLLMMK..",
    ".KLXLMMDK.",
    "KLXLLMMMDK",
    "KKKKKKKKKK",
    "KLLLMMMMDK",
    ".KLLMMMDK.",
    "..KLMMDK..",
    "...KMDK...",
    "....KK....",
]
GEMS = {
    "gem_blue": {"L": (130, 196, 255), "M": (54, 124, 232), "D": (26, 62, 164)},
    "gem_green": {"L": (150, 255, 178), "M": (44, 204, 104), "D": (20, 120, 62)},
    "gem_red": {"L": (255, 160, 160), "M": (234, 54, 76), "D": (142, 22, 44)},
}
for name, cols in GEMS.items():
    pal = {"K": (20, 14, 34), "X": (255, 255, 255)}
    pal.update(cols)
    sprite(GEM, pal, 3).save(os.path.join(OUT, name + ".png"))

# ---------------------------------------------------------------- hearts
HEART = [
    ".KK..KK.",
    "KRRKKRRK",
    "KRWRRRRK",
    "KRRRRRRK",
    ".KRRRRK.",
    "..KRRK..",
    "...KK...",
]
sprite(HEART, {"K": (24, 12, 30), "R": (236, 52, 80), "W": (255, 190, 200)}, 3).save(os.path.join(OUT, "heart.png"))
sprite(HEART, {"K": (24, 12, 30), "R": (62, 50, 76), "W": (62, 50, 76)}, 3).save(os.path.join(OUT, "heart_empty.png"))

# ---------------------------------------------------------------- cave background (drawn at half-res, then x2)
random.seed(7)
W, H = 250, 150
FLOOR = 137
bg = Image.new("RGB", (W, H))
px = bg.load()
for y in range(H):
    t = y / H
    base = (int(30 + 34 * t), int(22 + 24 * t), int(52 + 40 * t))
    for x in range(W):
        px[x, y] = base

# brick wall
BH, BW = 8, 16
for row in range(0, FLOOR // BH + 1):
    off = (BW // 2) if row % 2 else 0
    for bx in range(-BW, W + BW, BW):
        x0, y0 = bx + off, row * BH
        shade = random.randint(-7, 7)
        for y in range(y0, min(y0 + BH, FLOOR)):
            for x in range(x0, x0 + BW):
                if 0 <= x < W and 0 <= y < H:
                    r, g, b = px[x, y]
                    if y == y0 or x == x0:                      # mortar
                        px[x, y] = (max(r - 10, 0), max(g - 8, 0), max(b - 12, 0))
                    elif y == y0 + 1:                            # top highlight
                        px[x, y] = (r + 8 + shade, g + 6 + shade, b + 10 + shade)
                    else:
                        px[x, y] = (r + shade, g + shade, b + shade)

# stalactites
x = 0
while x < W:
    w = random.randint(6, 15)
    h = random.randint(8, 26)
    for i in range(w):
        # triangle taper
        hh = int(h * (1 - abs((i - w / 2) / (w / 2))))
        for y in range(hh):
            c = (22, 16, 38) if y < hh - 2 else (74, 60, 104)
            px[x + i if x + i < W else W - 1, y] = c
    x += w + random.randint(0, 14)

# floor slabs
for y in range(FLOOR, H):
    for x in range(W):
        d = y - FLOOR
        if d == 0:
            px[x, y] = (112, 98, 150)
        elif d == 1:
            px[x, y] = (84, 72, 116)
        else:
            px[x, y] = (46 + (d * 2), 38 + d, 70 + d * 2)
for y in range(FLOOR + 2, H, 6):
    for x in range(W):
        px[x, y] = (26, 20, 42)
for row, y0 in enumerate(range(FLOOR + 2, H, 6)):
    off = 12 if row % 2 else 0
    for x0 in range(off, W, 24):
        for y in range(y0, min(y0 + 6, H)):
            px[x0, y] = (26, 20, 42)

# torch brackets
for tx in (37, 212):
    for y in range(66, 80):
        px[tx, y] = (84, 54, 34)
        px[tx + 1, y] = (60, 38, 26)
    for dx in range(-3, 5):
        px[tx + dx, 65] = (80, 80, 96)
        px[tx + dx, 66] = (52, 52, 66)
    for dx in range(-2, 4):
        px[tx + dx, 64] = (70, 70, 86)

# tiny glow crystals along the floor edge
for cx in (22, 70, 128, 176, 232):
    col = random.choice([(110, 170, 255), (190, 120, 255), (120, 255, 200)])
    dark = tuple(int(c * 0.55) for c in col)
    for i, h in enumerate((3, 5, 4)):
        for y in range(FLOOR - h, FLOOR):
            px[cx + i * 2, y] = col if y == FLOOR - h else dark
        px[cx + i * 2, FLOOR - h] = (255, 255, 255)

bg = bg.resize((W * 2, H * 2), Image.NEAREST)

# vignette
arr = np.asarray(bg).astype(np.float32)
yy, xx = np.mgrid[0:H * 2, 0:W * 2]
d = np.sqrt(((xx - W) / W) ** 2 + ((yy - H * 0.85) / (H * 1.2)) ** 2)
arr *= np.clip(1.2 - 0.4 * d ** 1.6, 0.55, 1.15)[..., None]
Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).save(os.path.join(OUT, "bg.png"))
print("images written to", OUT)
