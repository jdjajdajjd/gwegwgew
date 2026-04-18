# Installation (Windows PowerShell):
#   pip install pillow
#
# Run:
#   python tools/process_icons_blackbg.py

import sys
import io
from collections import deque
from pathlib import Path

from PIL import Image, ImageFilter

# ── Tunables ──────────────────────────────────────────────────────────────────

# Pixels with brightness <= this value (0–255) are candidates for BFS removal.
# Raise to catch more grey fringe, lower to be more conservative.
EDGE_BG_THRESHOLD = 30

# Gaussian blur radius applied to the BFS mask before compositing.
# Softens the hard BFS boundary so edges don't look aliased.
# 0 = no feathering (sharp cutout), 2–4 = subtle softening.
ALPHA_FEATHER = 2

# Empty space on each side inside the 1024 canvas (px).
PADDING = 48

# ── Fixed config ──────────────────────────────────────────────────────────────

CANVAS_SIZE = 1024
SUPPORTED = {".webp", ".png", ".jpg", ".jpeg"}

ROOT = Path(__file__).parent.parent / "src" / "assets" / "icons"
INPUT_DIR = ROOT / "raw"
OUTPUT_DIR = ROOT / "processed_blackbg"


# ── Core helpers ──────────────────────────────────────────────────────────────

def build_bfs_mask(img_rgb: Image.Image, threshold: int) -> Image.Image:
    """Return a grayscale mask (L mode): 255 = keep, 0 = background.

    Background = near-black pixels reachable via 4-connectivity BFS
    from any border pixel. Interior dark pixels are preserved.
    """
    pixels = img_rgb.load()
    w, h = img_rgb.size

    def brightness(x, y):
        r, g, b = pixels[x, y]
        return (r * 299 + g * 587 + b * 114) // 1000

    def is_bg_candidate(x, y):
        return brightness(x, y) <= threshold

    visited = bytearray(w * h)  # flat bool array, faster than list-of-list

    queue = deque()

    def enqueue(x, y):
        idx = y * w + x
        if not visited[idx] and is_bg_candidate(x, y):
            visited[idx] = 1
            queue.append((x, y))

    # Seed from all four borders
    for x in range(w):
        enqueue(x, 0)
        enqueue(x, h - 1)
    for y in range(1, h - 1):
        enqueue(0, y)
        enqueue(w - 1, y)

    while queue:
        cx, cy = queue.popleft()
        if cx > 0:     enqueue(cx - 1, cy)
        if cx < w - 1: enqueue(cx + 1, cy)
        if cy > 0:     enqueue(cx, cy - 1)
        if cy < h - 1: enqueue(cx, cy + 1)

    # Build mask image: visited → 0 (transparent), rest → 255 (opaque)
    mask = Image.new("L", (w, h))
    mask_pixels = mask.load()
    for y in range(h):
        for x in range(w):
            mask_pixels[x, y] = 0 if visited[y * w + x] else 255

    return mask


def feather_mask(mask: Image.Image, radius: int) -> Image.Image:
    """Soften hard BFS edges with a Gaussian blur, then re-clamp so the
    interior stays fully opaque and only the boundary gets the gradient."""
    if radius <= 0:
        return mask
    blurred = mask.filter(ImageFilter.GaussianBlur(radius=radius))
    # Re-compose: take the min so blurring never expands opaque area,
    # only softens the transition at the boundary.
    import PIL.ImageChops as chops
    return chops.darker(mask, blurred)


def apply_mask_to_image(img: Image.Image, mask: Image.Image) -> Image.Image:
    """Place mask as the alpha channel of img (converted to RGBA)."""
    rgba = img.convert("RGBA")
    r, g, b, _ = rgba.split()
    return Image.merge("RGBA", (r, g, b, mask))


def crop_to_content(img: Image.Image) -> Image.Image:
    """Trim transparent border."""
    bbox = img.getbbox()
    return img.crop(bbox) if bbox else img


def fit_to_canvas(img: Image.Image, canvas: int, padding: int) -> Image.Image:
    """Scale to fit inside (canvas - 2*padding), centre on transparent canvas."""
    max_side = canvas - padding * 2
    img.thumbnail((max_side, max_side), Image.LANCZOS)
    result = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
    x = (canvas - img.width) // 2
    y = (canvas - img.height) // 2
    result.paste(img, (x, y), img)
    return result


# ── Per-file pipeline ─────────────────────────────────────────────────────────

def process_file(src: Path, dst: Path) -> None:
    print(f"  Processing: {src.name}")

    img = Image.open(src).convert("RGB")

    mask = build_bfs_mask(img, EDGE_BG_THRESHOLD)
    mask = feather_mask(mask, ALPHA_FEATHER)

    result = apply_mask_to_image(img, mask)
    result = crop_to_content(result)
    result = fit_to_canvas(result, CANVAS_SIZE, PADDING)

    dst.parent.mkdir(parents=True, exist_ok=True)
    result.save(dst, format="PNG")
    print(f"  Saved:      {dst.name}")


# ── Entry point ───────────────────────────────────────────────────────────────

def main():
    if not INPUT_DIR.exists():
        print(f"ERROR: Input directory not found: {INPUT_DIR}")
        sys.exit(1)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    files = [f for f in sorted(INPUT_DIR.iterdir()) if f.suffix.lower() in SUPPORTED]

    if not files:
        print(f"No supported files found in {INPUT_DIR}")
        return

    print(f"Found {len(files)} file(s) in {INPUT_DIR}")
    print(f"Settings: EDGE_BG_THRESHOLD={EDGE_BG_THRESHOLD}, ALPHA_FEATHER={ALPHA_FEATHER}, PADDING={PADDING}\n")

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
