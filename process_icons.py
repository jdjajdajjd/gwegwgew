# Installation (Windows PowerShell):
#   pip install pillow rembg onnxruntime
#
# Run:
#   python tools/process_icons.py

import sys
import io
import os
from collections import deque
from pathlib import Path

try:
    from rembg import remove
except ImportError:
    print("ERROR: rembg is not installed.")
    print("Run: pip install rembg onnxruntime")
    sys.exit(1)

from PIL import Image

CANVAS_SIZE = 1024
PADDING = 48
SUPPORTED = {".webp", ".png", ".jpg", ".jpeg"}

# Max brightness (0–255) for a pixel to be considered dark background.
# Only pixels reachable from image edges via BFS are removed.
EDGE_BG_THRESHOLD = 20

ROOT = Path(__file__).parent.parent / "src" / "assets" / "icons"
INPUT_DIR = ROOT / "raw"
OUTPUT_DIR = ROOT / "processed_v1"


def remove_edge_dark_background(img: Image.Image, threshold: int = EDGE_BG_THRESHOLD) -> Image.Image:
    """BFS from all border pixels. Marks dark, non-transparent pixels reachable
    from the edges as fully transparent. Interior dark pixels are untouched."""
    if img.mode != "RGBA":
        img = img.convert("RGBA")

    pixels = img.load()
    w, h = img.size

    def is_dark_bg(x, y):
        r, g, b, a = pixels[x, y]
        if a == 0:
            return False  # already transparent — skip
        brightness = (r * 299 + g * 587 + b * 114) // 1000
        return brightness <= threshold

    visited = [[False] * h for _ in range(w)]
    queue = deque()

    for x in range(w):
        for y in (0, h - 1):
            if not visited[x][y] and is_dark_bg(x, y):
                visited[x][y] = True
                queue.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            if not visited[x][y] and is_dark_bg(x, y):
                visited[x][y] = True
                queue.append((x, y))

    while queue:
        cx, cy = queue.popleft()
        pixels[cx, cy] = (0, 0, 0, 0)
        for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
            if 0 <= nx < w and 0 <= ny < h and not visited[nx][ny] and is_dark_bg(nx, ny):
                visited[nx][ny] = True
                queue.append((nx, ny))

    return img


def crop_to_content(img: Image.Image) -> Image.Image:
    """Crop transparent edges, keeping only the bounding box of non-transparent pixels."""
    if img.mode != "RGBA":
        img = img.convert("RGBA")
    bbox = img.getbbox()
    if bbox is None:
        return img
    return img.crop(bbox)


def fit_to_canvas(img: Image.Image, canvas: int, padding: int) -> Image.Image:
    """Fit image into canvas with padding, centered on transparent background."""
    max_size = canvas - padding * 2
    img.thumbnail((max_size, max_size), Image.LANCZOS)

    result = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
    x = (canvas - img.width) // 2
    y = (canvas - img.height) // 2
    result.paste(img, (x, y), img)
    return result


def process_file(src: Path, dst: Path) -> None:
    print(f"  Processing: {src.name}")

    with open(src, "rb") as f:
        raw_bytes = f.read()

    output_bytes = remove(raw_bytes)

    img = Image.open(io.BytesIO(output_bytes)).convert("RGBA")
    img = remove_edge_dark_background(img)
    img = crop_to_content(img)
    img = fit_to_canvas(img, CANVAS_SIZE, PADDING)

    dst.parent.mkdir(parents=True, exist_ok=True)
    img.save(dst, format="PNG")
    print(f"  Saved:      {dst.name}")


def main():
    if not INPUT_DIR.exists():
        print(f"ERROR: Input directory not found: {INPUT_DIR}")
        sys.exit(1)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    files = [f for f in sorted(INPUT_DIR.iterdir()) if f.suffix.lower() in SUPPORTED]

    if not files:
        print(f"No supported files found in {INPUT_DIR}")
        return

    print(f"Found {len(files)} file(s) in {INPUT_DIR}\n")

    ok = 0
    errors = []

    for i, src in enumerate(files, 1):
        dst = OUTPUT_DIR / (src.stem + ".png")
        print(f"[{i}/{len(files)}]")
        try:
            process_file(src, dst)
            ok += 1
        except Exception as e:
            msg = f"{src.name}: {e}"
            errors.append(msg)
            print(f"  ERROR: {msg}")
        print()

    print(f"Done. {ok}/{len(files)} succeeded.")
    if errors:
        print(f"\nFailed ({len(errors)}):")
        for e in errors:
            print(f"  - {e}")


if __name__ == "__main__":
    main()
