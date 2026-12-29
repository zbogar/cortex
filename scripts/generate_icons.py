"""Generate crisp dark-mode Cortex PWA PNG icons (180x180, 192x192, 512x512)."""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ICONS_DIR = PROJECT_ROOT / "app" / "views" / "static" / "icons"


def draw_icon(size: int) -> Image.Image:
    # Draw at 4x supersampling for silky smooth anti-aliased curves
    scale = 4
    s = size * scale
    img = Image.new("RGBA", (s, s), (9, 12, 20, 255))
    draw = ImageDraw.Draw(img)

    # Diagonal gradient rounded badge
    pad = int(s * 0.08)
    radius = int(s * 0.24)
    for y in range(pad, s - pad):
        t = (y - pad) / max(1, (s - 2 * pad))
        r = int(91 + (124 - 91) * t)
        g = int(140 + (58 - 140) * t)
        b = int(255 + (237 - 255) * t)
        draw.line([(pad, y), (s - pad, y)], fill=(r, g, b, 255))

    mask = Image.new("L", (s, s), 0)
    mask_draw = ImageDraw.Draw(mask)
    mask_draw.rounded_rectangle(
        [pad, pad, s - pad, s - pad], radius=radius, fill=255
    )
    bg = Image.new("RGBA", (s, s), (9, 12, 20, 255))
    bg.paste(img, (0, 0), mask)
    draw = ImageDraw.Draw(bg)

    # Crisp geometric 'C' arc with rounded endcaps + small neural accent dot
    cx, cy = s / 2.0, s / 2.0
    arc_r = s * 0.255
    stroke = max(12, int(s * 0.095))
    bbox = [cx - arc_r, cy - arc_r, cx + arc_r, cy + arc_r]
    start_deg = 42
    end_deg = 318
    draw.arc(bbox, start=start_deg, end=end_deg, fill=(255, 255, 255, 255), width=stroke)

    # Rounded endcaps on the 'C' arc
    r_mid = arc_r - stroke / 2.0
    cap_r = stroke / 2.0
    for deg in (start_deg, end_deg):
        rad = math.radians(deg)
        ex = cx + r_mid * math.cos(rad)
        ey = cy + r_mid * math.sin(rad)
        draw.ellipse(
            [ex - cap_r, ey - cap_r, ex + cap_r, ey + cap_r],
            fill=(255, 255, 255, 255),
        )

    # Subtle glowing center-right neural dot
    dot_r = s * 0.048
    dx = cx + s * 0.14
    draw.ellipse(
        [dx - dot_r, cy - dot_r, dx + dot_r, cy + dot_r],
        fill=(186, 230, 253, 255),
    )

    return bg.resize((size, size), Image.Resampling.LANCZOS).convert("RGB")


def main() -> None:
    ICONS_DIR.mkdir(parents=True, exist_ok=True)
    targets = {
        "apple-touch-icon.png": 180,
        "icon-192.png": 192,
        "icon-512.png": 512,
    }
    for filename, sz in targets.items():
        out = ICONS_DIR / filename
        draw_icon(sz).save(out, format="PNG")
        print(f"Generated {out} ({sz}x{sz})")


if __name__ == "__main__":
    main()
