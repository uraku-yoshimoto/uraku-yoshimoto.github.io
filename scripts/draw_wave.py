"""Draw assets/wave.svg, the line ribbon at the page edge. Run only to change its shape or colours.

The curves repeat every H, so the image tiles vertically without a seam on a page of any length.
"""
from math import cos, pi, sin
from pathlib import Path

W, H, STEPS = 240, 1200, 20
GREEN, BLUE = "#8fd9b6", "#93bdf0"

# each edge: (centre, [(harmonic, amplitude, phase), ...]); a ribbon is the lines between two edges
RIBBONS = [
    ((112, [(1, 34, 0.2), (2, 52, 0.0)]), (128, [(1, 30, 2.4), (2, 50, 2.1)]), 24, "a"),
    ((118, [(1, 30, 3.4), (2, 54, 3.3)]), (124, [(1, 36, 5.2), (2, 40, 4.6)]), 21, "b"),
]


def edge(e, y):
    c, waves = e
    w = 2 * pi / H
    return (c + sum(a * sin(n * w * y + p) for n, a, p in waves),
            sum(a * n * w * cos(n * w * y + p) for n, a, p in waves))


def line(a, b, t):
    h, d = H / STEPS, []
    for i in range(STEPS + 1):
        y = i * h
        (xa, da), (xb, db) = edge(a, y), edge(b, y)
        x, dx = xa + (xb - xa) * t, da + (db - da) * t
        if i == 0:
            d.append(f"M{x:.1f} 0C{x + dx * h / 3:.1f} {h / 3:.0f}")
        else:
            d.append(f" {x - dx * h / 3:.1f} {y - h / 3:.0f} {x:.1f} {y:.0f}")
            if i < STEPS:
                d.append(f" {x + dx * h / 3:.1f} {y + h / 3:.0f}")
    return "".join(d)


def gradient(gid, c1, c2):
    stops = "".join(f'<stop offset="{o}" stop-color="{c}"/>'
                    for o, c in ((0, c1), (.25, c2), (.5, c1), (.75, c2), (1, c1)))
    return (f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="0" y2="{H}">'
            f"{stops}</linearGradient>")


groups = "".join(
    f'<g stroke="url(#{g})">' + "".join(f'<path d="{line(a, b, k / (n - 1))}"/>' for k in range(n)) + "</g>"
    for a, b, n, g in RIBBONS)
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">'
       f'<defs>{gradient("a", GREEN, BLUE)}{gradient("b", BLUE, GREEN)}</defs>'
       f'<g fill="none" stroke-width=".55">{groups}</g></svg>\n')
out = Path(__file__).resolve().parent.parent / "assets" / "wave.svg"
out.write_text(svg, encoding="utf-8")
print(out, len(svg) // 1024, "KB")
