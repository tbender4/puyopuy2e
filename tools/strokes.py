"""tools/strokes.py - Continuous SDF rounded vector-stroke rasterizer (stdlib-only).

Used by PS1 custom lettering (tools/ps1_screens.py): OP/END.DAT bad ending and OPT/AAA header."""
import math

_K = 0.55228475  # exact cubic Bezier kappa for a quarter-ellipse


def _arc_quads(x0, y0, x1, y1):
    """Exact 4-quarter cubic Bezier ellipse inside [x0..x1] x [y0..y1]."""
    cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
    rx, ry = (x1 - x0) * 0.5, (y1 - y0) * 0.5
    kx, ky = rx * _K, ry * _K
    return (
        ((cx, y0), (cx + kx, y0), (x1, cy - ky), (x1, cy)),
        ((x1, cy), (x1, cy + ky), (cx + kx, y1), (cx, y1)),
        ((cx, y1), (cx - kx, y1), (x0, cy + ky), (x0, cy)),
        ((x0, cy), (x0, cy - ky), (cx - kx, y0), (cx, y0)),
    )


def _right_bowl(x_stem, x_flat, x_max, y0, y1):
    """True kappa-0.5523 semicircular right bowl from x_stem to x_max over [y0..y1]."""
    cy, rx, ry = (y0 + y1) * 0.5, x_max - x_flat, (y1 - y0) * 0.5
    kx, ky = rx * _K, ry * _K
    return (
        ((x_stem, y0), (x_flat, y0)),
        ((x_flat, y0), (x_flat + kx, y0), (x_max, cy - ky), (x_max, cy)),
        ((x_max, cy), (x_max, cy + ky), (x_flat + kx, y1), (x_flat, y1)),
        ((x_flat, y1), (x_stem, y1)),
    )


# Mathematically exact rounded glyphs for OPT/AAA ("A MESSAGE FROM AAA") in [0..1] x [0..1].
ROUNDED = {
    'A': (1.02, (((0.10, 0.94), (0.50, 0.06)), ((0.50, 0.06), (0.90, 0.94)), ((0.22, 0.68), (0.78, 0.68)))),
    'E': (0.88, (((0.16, 0.06), (0.16, 0.94)), ((0.16, 0.06), (0.86, 0.06)),
                 ((0.16, 0.50), (0.74, 0.50)), ((0.16, 0.94), (0.86, 0.94)))),
    'F': (0.86, (((0.16, 0.06), (0.16, 0.94)), ((0.16, 0.06), (0.86, 0.06)), ((0.16, 0.50), (0.74, 0.50)))),
    'G': (1.02, (
        ((0.88, 0.22), (0.80, 0.08), (0.68, 0.06), (0.50, 0.06)),
        ((0.50, 0.06), (0.50 - 0.42 * _K, 0.06), (0.08, 0.50 - 0.44 * _K), (0.08, 0.50)),
        ((0.08, 0.50), (0.08, 0.50 + 0.44 * _K), (0.50 - 0.42 * _K, 0.94), (0.52, 0.94)),
        ((0.52, 0.94), (0.72, 0.94), (0.86, 0.84), (0.88, 0.72)),
        ((0.88, 0.72), (0.88, 0.52)),
        ((0.52, 0.52), (0.88, 0.52)),
    )),
    'M': (1.20, (((0.10, 0.94), (0.10, 0.06)), ((0.10, 0.06), (0.50, 0.56)),
                 ((0.50, 0.56), (0.90, 0.06)), ((0.90, 0.06), (0.90, 0.94)))),
    'O': (1.02, _arc_quads(0.08, 0.06, 0.92, 0.94)),
    'R': (0.98, (((0.14, 0.94), (0.14, 0.06)), *_right_bowl(0.14, 0.56, 0.88, 0.06, 0.56),
                 ((0.54, 0.56), (0.88, 0.94)))),
    'S': (0.94, (
        ((0.84, 0.20), (0.82, 0.08), (0.68, 0.06), (0.50, 0.06)),
        ((0.50, 0.06), (0.28, 0.06), (0.14, 0.14), (0.14, 0.28)),
        ((0.14, 0.28), (0.14, 0.42), (0.30, 0.47), (0.50, 0.50)),
        ((0.50, 0.50), (0.70, 0.53), (0.86, 0.58), (0.86, 0.72)),
        ((0.86, 0.72), (0.86, 0.86), (0.72, 0.94), (0.50, 0.94)),
        ((0.50, 0.94), (0.32, 0.94), (0.18, 0.92), (0.16, 0.80)),
    )),
}


def _segs(pts):
    n = len(pts)
    if n == 2:
        poly = pts
    else:
        poly = []
        for s in range(17):
            t, u = s / 16.0, 1.0 - s / 16.0
            if n == 3:
                poly.append((u * u * pts[0][0] + 2 * u * t * pts[1][0] + t * t * pts[2][0],
                             u * u * pts[0][1] + 2 * u * t * pts[1][1] + t * t * pts[2][1]))
            else:
                poly.append((u ** 3 * pts[0][0] + 3 * u * u * t * pts[1][0] + 3 * u * t * t * pts[2][0] + t ** 3 * pts[3][0],
                             u ** 3 * pts[0][1] + 3 * u * u * t * pts[1][1] + 3 * u * t * t * pts[2][1] + t ** 3 * pts[3][1]))
    return [(poly[i][0], poly[i][1], poly[i + 1][0], poly[i + 1][1]) for i in range(len(poly) - 1)]


def _hit(fx, fy, segs, r2):
    for ax, ay, bx, by in segs:
        vx, vy = bx - ax, by - ay
        l2 = vx * vx + vy * vy
        t = 0.0 if l2 == 0.0 else max(0.0, min(1.0, ((fx - ax) * vx + (fy - ay) * vy) / l2))
        if (fx - ax - t * vx) ** 2 + (fy - ay - t * vy) ** 2 <= r2:
            return True
    return False


def stroke(mask, pts, r):
    """Exact continuous signed-distance rasterization to smooth rounded capsules."""
    h, w, r2, segs = len(mask), len(mask[0]), r * r, _segs(pts)
    xs = [x for s in segs for x in (s[0], s[2])]
    ys = [y for s in segs for y in (s[1], s[3])]
    for py in range(max(0, int(math.floor(min(ys) - r - 1))), min(h, int(math.ceil(max(ys) + r + 1)) + 1)):
        fy = py + 0.5
        for px in range(max(0, int(math.floor(min(xs) - r - 1))), min(w, int(math.ceil(max(xs) + r + 1)) + 1)):
            if not mask[py][px] and _hit(px + 0.5, fy, segs, r2):
                mask[py][px] = 1


def clean_nubs(mask):
    """Remove any isolated 1px nub (fill pixel with <= 1 cardinal neighbor)."""
    h, w = len(mask), len(mask[0])
    drop = [(x, y) for y in range(h) for x in range(w) if mask[y][x]
            and sum(1 for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1))
                    if 0 <= x + dx < w and 0 <= y + dy < h and mask[y + dy][x + dx]) <= 1]
    for x, y in drop:
        mask[y][x] = 0


def glyph(mask, strokes, x, y, w, h, r, tilt=0.0):
    """Draw a normalized [0..1]x[0..1] stroke sequence onto binary mask."""
    ca, sa = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    cx, cy = x + w * 0.5, y + h * 0.5
    for s in strokes:
        stroke(mask, [((x + u * w - cx) * ca - (y + v * h - cy) * sa + cx,
                       (x + u * w - cx) * sa + (y + v * h - cy) * ca + cy) for u, v in s], r)


def render_text_aa(text, W, H, ch_w, ch_h, r, gap, space_w, y0, ss=4):
    """Render centred text at ss x ss supersampling and return WxH coverage in [0.0..1.0]."""
    widths = [space_w if ch == ' ' else ch_w * ROUNDED[ch][0] for ch in text]
    x = (W - (sum(widths) + gap * max(0, len(text) - 1))) * 0.5
    hi = [[0] * (W * ss) for _ in range(H * ss)]
    for ch, gw in zip(text, widths):
        if ch != ' ':
            glyph(hi, ROUNDED[ch][1], x * ss, y0 * ss, gw * ss, ch_h * ss, r * ss)
        x += gw + gap
    clean_nubs(hi)
    inv = 1.0 / (ss * ss)
    return [[sum(hi[y * ss + dy][x * ss + dx] for dy in range(ss) for dx in range(ss)) * inv
             for x in range(W)] for y in range(H)]
