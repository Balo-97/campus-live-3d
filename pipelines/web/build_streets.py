"""Streets for Campus Live 3D (site/data/streets.json) from the project's OpenStreetMap road extract.

Input : data/raw/osm_traffic/uncc_network.osm.xml (Overpass extract of every highway way, 29 Nov 2026, ODbL)
        site/data/twin.json (frame constants and the model's coverage polygon)
Output: site/data/streets.json
  streets  one entry per street name: n full name, ab label text (abbreviated), k main class, len centreline length in
           the model (m, one-way pairs counted once), lanes, mph, ref, ow (share one-way), b (has a bridge)
  segs     one entry per road piece to draw: s street index (-1 unnamed), k class, w width (m), f flags
           (1 one-way, 2 bridge, 4 ramp or link), l lanes, m mph, o OSM way id, p flat x,y list in the local frame
  labels   name anchors: s street index, a [x1, y1, x2, y2], a straight stretch of the street; the page shows the name
           along it once that stretch is longer on screen than the name.
Usage: python3 pipelines/web/build_streets.py [osm.xml] [twin.json] [out.json]   (defaults: the project's own files)
"""
import collections, json, math, os, pathlib, re, sys, xml.etree.ElementTree as ET
from shapely.geometry import LineString, MultiLineString, Polygon
from shapely.ops import linemerge
from shapely.validation import make_valid

ROOT = os.environ.get("TWIN_ROOT") or str(pathlib.Path(__file__).resolve().parents[2])   # the Charlotte Twin Project folder
SITE = os.path.join(ROOT, "web", "campus_live_3d")
OSM = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "data", "raw", "osm_traffic", "uncc_network.osm.xml")
TWIN = sys.argv[2] if len(sys.argv) > 2 else os.path.join(SITE, "data", "twin.json")
OUT = sys.argv[3] if len(sys.argv) > 3 else os.path.join(SITE, "data", "streets.json")

meta = json.load(open(TWIN))["meta"]
LAT0, LON0 = meta["origin"]; MLAT, MLON = meta["mlat"], meta["mlon"]
cov = meta["cov"]
COV = make_valid(Polygon(list(zip(cov[0::2], cov[1::2])))).buffer(-1.5)

# classes in drawing order of importance; links take their parent's class and the ramp flag
CLASSES = ["motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential", "living_street", "service", "busway"]
NAMES = ["Motorway", "Trunk road", "Primary road", "Secondary road", "Tertiary road", "Minor road", "Residential street", "Living street", "Service road", "Busway"]
WIDTH = {"motorway": 11.0, "trunk": 12.0, "primary": 12.0, "secondary": 10.0, "tertiary": 8.5, "unclassified": 7.0,
         "residential": 7.0, "living_street": 5.5, "service": 5.0, "busway": 6.5}
SKIP_SERVICE = {"parking_aisle", "driveway", "drive-through", "emergency_access"}

root = ET.parse(OSM).getroot()
nodes = {}
ways = []
for el in root:
    if el.tag == "node":
        nodes[el.get("id")] = ((float(el.get("lon")) - LON0) * MLON, (float(el.get("lat")) - LAT0) * MLAT)
    elif el.tag == "way":
        t = {x.get("k"): x.get("v") for x in el.findall("tag")}
        ways.append((int(el.get("id")), [n.get("ref") for n in el.findall("nd")], t))


def num(v):
    m = re.match(r"\s*(\d+(?:\.\d+)?)", v or "")
    return float(m.group(1)) if m else None


def norm(n):
    return re.sub(r"\s+", " ", n.replace(".", "")).strip().lower()


segs, kept = [], collections.Counter()
for wid, nds, t in ways:
    hw = t.get("highway", "")
    link = hw.endswith("_link")
    base = hw[:-5] if link else hw
    if base not in CLASSES or t.get("area") == "yes" or t.get("tunnel") not in (None, "no") or t.get("covered") == "yes":
        continue
    if base == "service" and t.get("service") in SKIP_SERVICE:
        continue
    pts = [nodes[n] for n in nds if n in nodes]
    if len(pts) < 2:
        continue
    g = LineString(pts).intersection(COV)
    if g.is_empty:
        continue
    parts = [g] if g.geom_type == "LineString" else [p for p in getattr(g, "geoms", []) if p.geom_type == "LineString"]
    lanes = num(t.get("lanes")); mph = num(t.get("maxspeed"))
    oneway = t.get("oneway") in ("yes", "1", "true") or (base == "motorway" and t.get("oneway") != "no") or t.get("junction") == "roundabout"
    if lanes:
        w = max(3.5, min(22.0, lanes * 3.4 + (0 if oneway else 0.6)))
    else:
        w = 6.0 if link else WIDTH[base]
        if oneway and not link and base not in ("service", "busway"):
            w *= 0.62
    f = (1 if oneway else 0) | (2 if t.get("bridge") not in (None, "no") else 0) | (4 if link else 0)
    for p in parts:
        if p.length < 2:
            continue
        p = p.simplify(0.4)
        segs.append({"name": t.get("name"), "ref": t.get("ref"), "k": CLASSES.index(base), "w": round(w, 1), "f": f,
                     "l": int(lanes) if lanes else 0, "m": int(mph) if mph else 0, "o": wid, "line": p})
        kept[base + ("_link" if link else "")] += 1

# streets by name (dots and spacing ignored: "J W Clay" and "J. W. Clay" are one street)
groups = collections.defaultdict(list)
for i, s in enumerate(segs):
    if s["name"]:
        groups[norm(s["name"])].append(i)

ABBR = {"boulevard": "Blvd", "street": "St", "road": "Rd", "drive": "Dr", "avenue": "Ave", "lane": "Ln", "court": "Ct",
        "circle": "Cir", "place": "Pl", "parkway": "Pkwy", "highway": "Hwy", "terrace": "Ter", "trail": "Trl",
        "crescent": "Cres", "square": "Sq", "expressway": "Expy"}
DIRS = {"north": "N", "south": "S", "east": "E", "west": "W"}


def abbr(n):
    w = n.split()
    if len(w) > 2 and w[0].lower() in DIRS:
        w[0] = DIRS[w[0].lower()]
    if len(w) > 1 and w[-1].lower() in ABBR:
        w[-1] = ABBR[w[-1].lower()]
    return " ".join(w)


def straight_run(line, s, rmax=95.0):
    """Half-length of the longest straight stretch centred at distance s along line, and its ends."""
    for R in (95, 75, 60, 48, 38, 30, 24, 18, 14):
        if R > rmax or s - R < 0 or s + R > line.length:
            continue
        a, b = line.interpolate(s - R), line.interpolate(s + R)
        ch = LineString([a, b])
        tol = max(1.6, 0.035 * R)
        if all(ch.distance(line.interpolate(q)) <= tol for q in [s - R + k * (2 * R) / 12 for k in range(13)]):
            return R, (a.x, a.y, b.x, b.y)
    return 0, None


streets, labels = [], []
sid_of = {}
for key, idx in sorted(groups.items(), key=lambda kv: -sum(segs[i]["line"].length for i in kv[1])):
    by_name = collections.Counter()
    for i in idx:
        by_name[segs[i]["name"]] += segs[i]["line"].length
    name = by_name.most_common(1)[0][0]
    tot = sum(segs[i]["line"].length for i in idx)
    ow = sum(segs[i]["line"].length for i in idx if segs[i]["f"] & 1)
    klen = collections.Counter()
    for i in idx:
        klen[segs[i]["k"]] += segs[i]["line"].length
    lanes = sorted({segs[i]["l"] for i in idx if segs[i]["l"]})
    mph = sorted({segs[i]["m"] for i in idx if segs[i]["m"]})
    refs = sorted({segs[i]["ref"] for i in idx if segs[i]["ref"]})
    sid = len(streets)
    streets.append({"n": name, "ab": abbr(name), "k": klen.most_common(1)[0][0], "len": round(tot - ow / 2),
                    "lanes": lanes, "mph": mph, "ref": "; ".join(refs), "ow": round(ow / tot, 2),
                    "b": int(any(segs[i]["f"] & 2 for i in idx))})
    for i in idx:
        sid_of[i] = sid
    # label anchors: the straightest stretch in each window of about 320 m, at least 130 m from another one of this street
    merged = linemerge(MultiLineString([segs[i]["line"] for i in idx]))
    lines = [merged] if merged.geom_type == "LineString" else list(merged.geoms)
    cands = []
    for ln in lines:
        if ln.length < 30:
            continue
        n = max(1, round(ln.length / 320))
        for k in range(n):
            lo, hi = ln.length * k / n, ln.length * (k + 1) / n
            best = (0, None)
            s = lo + 14
            while s <= hi - 14 or (best[0] == 0 and s <= hi):
                r = straight_run(ln, s)
                if r[0] > best[0]:
                    best = r
                s += 8
            if best[0] >= 14:
                cands.append(best)
    cands.sort(key=lambda c: -c[0])
    keep = []
    for R, a in cands:
        mx, my = (a[0] + a[2]) / 2, (a[1] + a[3]) / 2
        if all(math.hypot(mx - kx, my - ky) > 130 for kx, ky in keep):
            keep.append((mx, my))
            labels.append({"s": sid, "a": [round(v, 1) for v in a]})

out = {
    "v": 1,
    "source": "OpenStreetMap highway ways (Overpass extract of 29 Nov 2026), © OpenStreetMap contributors, ODbL",
    "classes": NAMES,
    "streets": streets,
    "segs": [{"s": sid_of.get(i, -1), "k": s["k"], "w": s["w"], "f": s["f"], "l": s["l"], "m": s["m"], "o": s["o"],
              "p": [round(v, 1) for xy in s["line"].coords for v in xy]} for i, s in enumerate(segs)],
    "labels": labels,
}
json.dump(out, open(OUT, "w"), separators=(",", ":"))
tot_len = sum(s["line"].length for s in segs)
print(f"{len(segs)} pieces, {tot_len / 1000:.1f} km of road, {len(streets)} named streets, {len(labels)} name anchors")
print(dict(kept))
