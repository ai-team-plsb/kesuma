"""Build app/static/warning/mys-map.json (light SVG paths) from geoBoundaries MYS ADM1 simplified GeoJSON.

Source: geoBoundaries gbOpen MYS ADM1 (https://www.geoboundaries.org/), file in data/raw/warning/.
Sabah and Sarawak are moved south-west (inset) so the map is compact; this is shown on the page.
    .venv\\Scripts\\python app\\data\\warning\\build_map.py
"""
import json
import math
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
SRC = os.path.join(ROOT, "data", "raw", "warning", "mys_adm1_simplified.geojson")
OUT = os.path.join(ROOT, "app", "static", "warning", "mys-map.json")
NAMES = {"Malacca": "Melaka", "Penang": "Pulau Pinang", "Kuala Lumpur": "W.P. Kuala Lumpur",
         "Putrajaya": "W.P. Putrajaya", "Labuan": "W.P. Labuan"}
SHIFT_LON = 4.5          # Borneo inset shift (degrees west)
SHIFT_LAT = 3.5          # Borneo inset shift (degrees south), keeps the map compact and tall
TOL = 0.012              # Douglas-Peucker tolerance (degrees)
MIN_AREA = 0.0006        # drop islands smaller than this (deg^2), except tiny territories


def dp(pts, tol):
    if len(pts) < 3:
        return pts
    (x1, y1), (x2, y2) = pts[0], pts[-1]
    dx, dy = x2 - x1, y2 - y1
    n = math.hypot(dx, dy) or 1e-12
    idx, dmax = 0, 0
    for i in range(1, len(pts) - 1):
        d = abs(dy * pts[i][0] - dx * pts[i][1] + x2 * y1 - y2 * x1) / n
        if d > dmax:
            idx, dmax = i, d
    if dmax > tol:
        return dp(pts[:idx + 1], tol)[:-1] + dp(pts[idx:], tol)
    return [pts[0], pts[-1]]


def simplify_ring(r, tol):
    """Douglas-Peucker for a closed ring: split at the point farthest from the start."""
    j = max(range(len(r)), key=lambda i: (r[i][0] - r[0][0]) ** 2 + (r[i][1] - r[0][1]) ** 2)
    return dp(r[:j + 1], tol)[:-1] + dp(r[j:], tol)


def area(r):
    return abs(sum(r[i][0] * r[(i + 1) % len(r)][1] - r[(i + 1) % len(r)][0] * r[i][1] for i in range(len(r)))) / 2


def centroid(r):
    a = sum(r[i][0] * r[(i + 1) % len(r)][1] - r[(i + 1) % len(r)][0] * r[i][1] for i in range(len(r))) / 2
    if abs(a) < 1e-12:
        return r[0]
    cx = sum((r[i][0] + r[(i + 1) % len(r)][0]) * (r[i][0] * r[(i + 1) % len(r)][1] - r[(i + 1) % len(r)][0] * r[i][1]) for i in range(len(r))) / (6 * a)
    cy = sum((r[i][1] + r[(i + 1) % len(r)][1]) * (r[i][0] * r[(i + 1) % len(r)][1] - r[(i + 1) % len(r)][0] * r[i][1]) for i in range(len(r))) / (6 * a)
    return [cx, cy]


def main():
    gj = json.load(open(SRC, encoding="utf8"))
    states = []
    for f in gj["features"]:
        name = NAMES.get(f["properties"]["shapeName"], f["properties"]["shapeName"])
        g = f["geometry"]
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        rings = [p[0] for p in polys]
        borneo = name in ("Sabah", "Sarawak", "W.P. Labuan")
        big = max(rings, key=area)
        keep = []
        for r in rings:
            if r is big or area(r) >= MIN_AREA or name.startswith("W.P."):
                keep.append(r)
        out = []
        for r in keep:
            s = simplify_ring(r, TOL)
            if len(s) >= 4:
                out.append([[x - (SHIFT_LON if borneo else 0), y - (SHIFT_LAT if borneo else 0)] for x, y in s])
        c = centroid([[x - (SHIFT_LON if borneo else 0), y - (SHIFT_LAT if borneo else 0)] for x, y in simplify_ring(big, TOL)])
        states.append({"name": name, "rings": out, "c": c})
    xs = [p[0] for s in states for r in s["rings"] for p in r]
    ys = [p[1] for s in states for r in s["rings"] for p in r]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    k = 1000 / (x1 - x0)
    k_y = k  # plain equirectangular; latitude span is small (cos 4 deg = 0.998)

    def P(p):
        return round((p[0] - x0) * k, 1), round((y1 - p[1]) * k_y, 1)

    res = {"viewBox": [0, 0, 1000, round((y1 - y0) * k_y)], "inset": "Sabah dan Sarawak digerakkan ke barat supaya peta padat.",
           "source": "geoBoundaries gbOpen MYS ADM1 (simplified)", "states": []}
    for s in states:
        d = ""
        for r in s["rings"]:
            pts = [P(p) for p in r]
            d += "M" + "L".join(f"{x:g},{y:g}" for x, y in pts) + "Z"
        cx, cy = P(s["c"])
        res["states"].append({"name": s["name"], "d": d, "cx": cx, "cy": cy})
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(res, open(OUT, "w", encoding="utf8"), separators=(",", ":"))
    print("wrote", OUT, os.path.getsize(OUT), "bytes", res["viewBox"])


if __name__ == "__main__":
    main()

