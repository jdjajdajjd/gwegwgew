from __future__ import annotations

import io
from pathlib import Path
from typing import Optional

try:
    from PIL import Image, ImageDraw, ImageFont, ImageOps
except Exception:  # pragma: no cover
    Image = None
    ImageDraw = None
    ImageFont = None
    ImageOps = None


ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "tmp"

# Template naming (new style): <CUR>-SCANNER-<ON|OFF>.png
TEMPLATE_BY_STATE_AND_CUR = {
    (True, "USD"): ROOT / "design" / "main" / "USD-SCANNER-ON.png",
    (False, "USD"): ROOT / "design" / "main" / "USD-SCANNER-OFF.png",
    (True, "EUR"): ROOT / "design" / "main" / "EUR-SCANNER-ON.png",
    (False, "EUR"): ROOT / "design" / "main" / "EUR-SCANNER-OFF.png",
    (True, "RUB"): ROOT / "design" / "main" / "RUB-SCANNER-ON.png",
    (False, "RUB"): ROOT / "design" / "main" / "RUB-SCANNER-OFF.png",
    (True, "UAH"): ROOT / "design" / "main" / "UAH-SCANNER-ON.png",
    (False, "UAH"): ROOT / "design" / "main" / "UAH-SCANNER-OFF.png",
}

# Fallback templates (legacy)
FALLBACK_ACTIVE = ROOT / "design" / "main" / "active.png"
FALLBACK_INACTIVE = ROOT / "design" / "main" / "inactive.png"

# Exact placement from user's Figma screenshots (canvas 1664x1000)
AVATAR_X = 130
AVATAR_Y = 210
AVATAR_W = 160
AVATAR_H = 160
AVATAR_RADIUS = 48

NAME_X = 321
NAME_Y = 263
NAME_MAX_W = 440

USD_X = 210
USD_Y = 550
USD_MAX_W = 376

LOCAL_X = 210
LOCAL_Y = 664
LOCAL_MAX_W = 376

WHITE = (255, 255, 255, 255)
PLACEHOLDER_AVATAR = (217, 217, 217)

NAME_SIZE = 80
USD_SIZE = 55        # from 54.9
LOCAL_SIZE = 55      # from 54.9


def _load_font(file_name: str, size: int):
    candidates = [
        ROOT / "design" / "fonts" / file_name,
        ROOT / "design" / file_name,
        ROOT / file_name,
    ]
    for p in candidates:
        try:
            if p.exists():
                return ImageFont.truetype(str(p), size)
        except Exception:
            pass
    return ImageFont.load_default()


def _fit_text(draw: ImageDraw.ImageDraw, text: str, font, max_width: int) -> str:
    value = (text or "").strip()
    if not value:
        return value
    if draw.textlength(value, font=font) <= max_width:
        return value
    cut = value
    while len(cut) > 1 and draw.textlength(cut + "...", font=font) > max_width:
        cut = cut[:-1]
    return cut + "..."


def _fmt_amount(value: float) -> str:
    # Match style from mockups: 1.700.238
    sign = "-" if value < 0 else ""
    amount = int(round(abs(value)))
    return f"{sign}{amount:,}".replace(",", ".")


def _resolve_template(active: bool, currency: str) -> Path:
    cur = (currency or "USD").upper()
    candidate = TEMPLATE_BY_STATE_AND_CUR.get((active, cur))
    if candidate and candidate.exists():
        return candidate
    return FALLBACK_ACTIVE if active else FALLBACK_INACTIVE


def generate_profile_card(
    *,
    tg_id: int,
    name: str,
    balance_usd: float,
    profit_usd: float,
    local_profit: str,
    currency: str = "USD",
    local_amount: Optional[float] = None,
    avatar_bytes: Optional[bytes] = None,
    theme: str = "classic",
    active: bool = False,
) -> Optional[Path]:
    if Image is None:
        return None

    template = _resolve_template(active, currency)
    if not template.exists():
        return None

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / f"profile_card_{tg_id}_{currency.lower()}_{'on' if active else 'off'}.png"

    card = Image.open(template).convert("RGBA")
    draw = ImageDraw.Draw(card)

    font_name = _load_font("Onest-Bold.ttf", NAME_SIZE)
    font_usd = _load_font("Onest-Bold.ttf", USD_SIZE)
    font_local = _load_font("Onest-Medium.ttf", LOCAL_SIZE)

    # Avatar
    if avatar_bytes:
        avatar = Image.open(io.BytesIO(avatar_bytes)).convert("RGB")
        avatar = ImageOps.fit(avatar, (AVATAR_W, AVATAR_H), method=Image.Resampling.LANCZOS)
    else:
        avatar = Image.new("RGB", (AVATAR_W, AVATAR_H), PLACEHOLDER_AVATAR)

    mask = Image.new("L", (AVATAR_W, AVATAR_H), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, AVATAR_W, AVATAR_H), radius=AVATAR_RADIUS, fill=255)
    card.paste(avatar.convert("RGBA"), (AVATAR_X, AVATAR_Y), mask)

    # Name
    name_text = _fit_text(draw, (name or "User").strip(), font_name, NAME_MAX_W)
    draw.text((NAME_X, NAME_Y), name_text, font=font_name, fill=WHITE)

    # USD amount (always shown)
    usd_text = _fit_text(draw, _fmt_amount(profit_usd), font_usd, USD_MAX_W)
    draw.text((USD_X, USD_Y), usd_text, font=font_usd, fill=WHITE)

    # Local amount (hidden for USD templates)
    cur = (currency or "USD").upper()
    if cur != "USD":
        local_value = local_amount if local_amount is not None else profit_usd
        local_text = _fit_text(draw, _fmt_amount(local_value), font_local, LOCAL_MAX_W)
        draw.text((LOCAL_X, LOCAL_Y), local_text, font=font_local, fill=WHITE)

    card.convert("RGB").save(out_path, format="PNG", optimize=True)
    return out_path
