"""Generate full-bleed Orbital Slate & Cobalt Cortex PWA PNG icons (180x180, 192x192, 512x512).

Full-bleed square canvas lets iOS apply its native squircle mask cleanly without
double-framing or inner border artifacts in dark/tinted Home Screen modes.
"""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ICONS_DIR = PROJECT_ROOT / "app" / "views" / "static" / "icons"

GROUND_RGB = (13, 16, 22)       # #0D1016 orbital slate
COBALT_RGB = (76, 141, 246)     # #4C8DF6 Antigravity cobalt
INK_RGB = (238, 242, 248)       # #EEF2F8 crisp off-white


def draw_icon(size: int) -> Image.Image:
    # 4x supersampling for crisp anti-aliased curves
    scale = 4
    s = size * scale
    img = Image.new("RGB", (s, s), GROUND_RGB)
    draw = ImageDraw.Draw(img)

    # Full-proportion geometric 'C' arc centered in safe area (matches native iOS icon weight)
    cx, cy = s / 2.0, s / 2.0
    arc_r = s * 0.305
    stroke = max(16, int(s * 0.118))
    bbox = [cx - arc_r, cy - arc_r, cx + arc_r, cy + arc_r]
    start_deg = 44
    end_deg = 316
    draw.arc(bbox, start=start_deg, end=end_deg, fill=COBALT_RGB, width=stroke)

    # Smooth rounded endcaps on the 'C' arc
    r_mid = arc_r - stroke / 2.0
    cap_r = stroke / 2.0
    for deg in (start_deg, end_deg):
        rad = math.radians(deg)
        ex = cx + r_mid * math.cos(rad)
        ey = cy + r_mid * math.sin(rad)
        draw.ellipse([ex - cap_r, ey - cap_r, ex + cap_r, ey + cap_r], fill=COBALT_RGB)

    # Crisp instrument telemetry dot at center-right
    dot_r = s * 0.056
    dx = cx + s * 0.145
    draw.ellipse([dx - dot_r, cy - dot_r, dx + dot_r, cy + dot_r], fill=INK_RGB)

    return img.resize((size, size), Image.Resampling.LANCZOS)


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
