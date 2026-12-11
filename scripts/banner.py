"""GitHub profile banner: a spinning 3D cross drawn in ASCII, with still ASCII stars around it.

Every frame is rendered here and stored in the SVG as plain text; SMIL steps through the
cross frames, so the banner needs no script and no external font.
Usage: python3 scripts/banner.py profile/banner.svg
"""
import math
import sys
from html import escape

out = sys.argv[1]

RAMP = " .:-=/+1#0"  # dark → bright
FRAMES, DUR = 36, 6

# ---------------------------------------------------------------- shapes


def flared_cross(x, y):
    """A slim cross whose arms widen towards the ends and then close to a sharp point.

    y = -1 is the top. Returns the height of the surface, or None outside.
    """
    cx, cy = 0.0, -0.2
    arms = [((0, -1), 0.62), ((0, 1), 1.0), ((-1, 0), 0.64), ((1, 0), 0.64)]
    w0, flare, tip = 0.135, 0.045, 0.72  # tip: where along the arm it starts to close
    px, py = x - cx, y - cy
    best = -1.0
    for (dx, dy), length in arms:
        t = px * dx + py * dy
        perp = abs(-px * dy + py * dx)
        if t < -w0 or t > length:
            continue
        u = max(t, 0) / length
        if u <= tip:
            half = w0 + flare * (u / tip) ** 2
        else:
            half = (w0 + flare) * ((1 - u) / (1 - tip)) ** 1.3
        best = max(best, half - perp)
    if best <= 0:
        return None
    return 0.26 * min(1.0, best / 0.12) ** 0.6


def sparkle(x, y):
    """A sharp four-point star (y = -1 is the top)."""
    s = abs(x) ** 0.6 + abs(y) ** 0.6
    if s >= 1:
        return None
    return 0.4 * (1 - s) ** 1.1


def sample(surface, n):
    def normal(x, y, sign):
        e = 1e-3
        z, zx, zy = surface(x, y), surface(x + e, y), surface(x, y + e)
        if z is None or zx is None or zy is None:
            return (0.0, 0.0, sign)
        dx, dy = (zx - z) / e, (zy - z) / e
        v = (-dx * sign, -dy * sign, sign)
        l = math.sqrt(sum(c * c for c in v))
        return tuple(c / l for c in v)

    pts = []
    for i in range(n):
        for j in range(n):
            x, y = -1 + 2 * i / (n - 1), -1 + 2 * j / (n - 1)
            z = surface(x, y)
            if z is not None:
                for sign in (1, -1):
                    pts.append((x, y, z * sign, normal(x, y, sign)))
    return pts


LIGHT = (-0.5, -0.6, 0.62)
_l = math.sqrt(sum(c * c for c in LIGHT))
LIGHT = tuple(c / _l for c in LIGHT)


def render(pts, cols, rows, spin, lean, tilt=0.28):
    """Spin around the vertical axis, lean in the picture plane, tilt, then rasterise."""
    zbuf = [[-9.0] * cols for _ in range(rows)]
    lum = [[None] * cols for _ in range(rows)]
    ct, st = math.cos(spin), math.sin(spin)
    cl, sl = math.cos(lean), math.sin(lean)
    cp, sp = math.cos(tilt), math.sin(tilt)
    for x, y, z, (nx, ny, nz) in pts:
        x1, z1 = x * ct + z * st, -x * st + z * ct
        nx1, nz1 = nx * ct + nz * st, -nx * st + nz * ct
        x2, y2 = x1 * cl - y * sl, x1 * sl + y * cl
        nx2, ny2 = nx1 * cl - ny * sl, nx1 * sl + ny * cl
        y3, z3 = y2 * cp - z1 * sp, y2 * sp + z1 * cp
        ny3, nz3 = ny2 * cp - nz1 * sp, ny2 * sp + nz1 * cp
        c = int((x2 + 1) / 2 * (cols - 1) + 0.5)
        r = int((y3 + 1) / 2 * (rows - 1) + 0.5)
        if 0 <= c < cols and 0 <= r < rows and z3 > zbuf[r][c]:
            zbuf[r][c] = z3
            d = nx2 * LIGHT[0] + ny3 * LIGHT[1] + nz3 * LIGHT[2]
            lum[r][c] = max(0.0, d) * 0.85 + 0.15
    return [
        "".join(" " if v is None else RAMP[1 + min(len(RAMP) - 2, int(v * (len(RAMP) - 1)))] for v in row)
        for row in lum
    ]


# ---------------------------------------------------------------- layout

W, H = 1200, 360
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace"
FONT = 8.6                 # every ASCII shape uses the same character size
CW, LH = FONT * 0.6, 8.4   # character cell, in px


def block(lines, x, y):
    """Text lines placed with their top-left corner at (x, y)."""
    return "".join(
        f'<text x="{x:.1f}" y="{y + (r + 0.8) * LH:.1f}">{escape(l.rstrip())}</text>'
        for r, l in enumerate(lines) if l.strip()
    )


# The cross: a square area of about 320 px on the left.
CROSS_X, CROSS_Y, SIDE = 110, 20, 320
ccols, crows = int(SIDE / CW), int(SIDE / LH)
cross_pts = sample(flared_cross, 520)
groups = []
for k in range(FRAMES):
    lines = render(cross_pts, ccols, crows, 2 * math.pi * k / FRAMES, lean=-0.3)
    a, b = k / FRAMES, (k + 1) / FRAMES
    if k == 0:
        anim = f'<animate attributeName="opacity" values="1;0;0" keyTimes="0;{b:.4f};1" calcMode="discrete" dur="{DUR}s" repeatCount="indefinite"/>'
    else:
        anim = f'<animate attributeName="opacity" values="0;1;0" keyTimes="0;{a:.4f};{b:.4f}" calcMode="discrete" dur="{DUR}s" repeatCount="indefinite"/>'
    groups.append(f'<g opacity="{1 if k == 0 else 0}">{anim}{block(lines, CROSS_X, CROSS_Y)}</g>')

# Three still stars around the cross: (left x, top y, size in px, spin, lean).
star_pts = sample(sparkle, 360)
STARS = [(20, 24, 130, 0.35, 0.15), (410, 22, 100, -0.4, -0.15), (400, 210, 130, 0.6, 0.25)]
stars = "".join(
    block(render(star_pts, int(size / CW), int(size / LH), spin, lean), sx, sy)
    for sx, sy, size, spin, lean in STARS
)

TX = 580
svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-labelledby="t d">
  <title id="t">Meghdad Jafari</title>
  <desc id="d">A spinning cross drawn in ASCII characters, with three ASCII stars around it, next to the name Meghdad Jafari, backend-first fullstack developer in Gothenburg, Sweden.</desc>
  <style>
    svg {{ --bg:#0A0A0A; --ink:#F2F2F2; --muted:#8A8A8A; --faint:#4A4A4A; --art:#EDEDED; --star:#CFCFCF; }}
    @media (prefers-color-scheme: light) {{
      svg {{ --bg:#FAFAFA; --ink:#111111; --muted:#666666; --faint:#B5B5B5; --art:#1A1A1A; --star:#3A3A3A; }}
    }}
    text {{ font-family:{MONO}; white-space:pre; }}
    .art text {{ font-size:{FONT}px; }}
  </style>
  <rect width="{W}" height="{H}" rx="14" fill="var(--bg)"/>
  <g class="art" xml:space="preserve">
    <g fill="var(--star)">{stars}</g>
    <g fill="var(--art)">
{chr(10).join('      ' + g for g in groups)}
    </g>
  </g>
  <g transform="translate({TX} 0)">
    <text y="92" font-size="13" letter-spacing="3" fill="var(--muted)">~/whoami</text>
    <text y="168" font-size="52" letter-spacing="-1" fill="var(--ink)">meghdad jafari</text>
    <text y="210" font-size="17" fill="var(--muted)">backend-first fullstack developer</text>
    <text y="236" font-size="17" fill="var(--muted)">gothenburg, sweden</text>
    <line x1="0" y1="268" x2="560" y2="268" stroke="var(--faint)" stroke-dasharray="2 6"/>
    <text y="300" font-size="14" letter-spacing="1" fill="var(--muted)">c# / .net  ·  react  ·  kubernetes  ·  gitops</text>
  </g>
</svg>
"""
open(out, "w").write(svg)
print(out, len(svg) // 1024, "KiB", ccols, "x", crows)
