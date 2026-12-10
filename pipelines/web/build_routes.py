"""Route network for Campus Live 3D (site/data/routes.json) from the project's OpenStreetMap highway extract.

Input : data/raw/osm_traffic/uncc_network.osm.xml (every highway way, Overpass 29 Nov 2026, ODbL)
        site/data/twin.json (frame constants and the model's coverage polygon)
Output: site/data/routes.json, a graph of walkable and drivable ways split at junctions, clipped to the model.
  names  street and path names
  classes  highway values, indexed by k
  nodes  base64 Int16 pairs: x, y in decimetres (local frame)
  edges  base64 arrays, one entry per edge:
         a, b (Uint16 node ids), k (Uint8 class), mph (Uint8, 0 = not mapped), f (Uint16 flags, below),
         n (Uint16 own name + 1), al (Uint16 + 1: the street a sidewalk runs along or a crossing crosses),
         g0 (Uint32 first intermediate point), gc (Uint16 number of intermediate points), o (Uint32 OSM way id, low bits)
  pts    base64 Int16 pairs: intermediate points of the edges, in decimetres
  flags  1 walk, 2 drive, 4 one-way a->b for cars, 8 steps, 16 bridge, 32 tunnel or covered, 64 crossing,
         128 sidewalk, 256 not wheelchair-accessible, 512 main road (walking on it is penalised), 1024 parking aisle
Usage: python3 pipelines/web/build_routes.py [osm.xml] [twin.json] [out.json]   (defaults: the project's own files)
"""
import base64, collections, json, math, os, pathlib, re, sys, xml.etree.ElementTree as ET
import numpy as np
from shapely.geometry import LineString, Point, Polygon
from shapely.strtree import STRtree
from shapely.validation import make_valid

ROOT = os.environ.get("TWIN_ROOT") or str(pathlib.Path(__file__).resolve().parents[2])   # the Charlotte Twin Project folder
SITE = os.path.join(ROOT, "web", "campus_live_3d")
OSM = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "data", "raw", "osm_traffic", "uncc_network.osm.xml")
TWIN = sys.argv[2] if len(sys.argv) > 2 else os.path.join(SITE, "data", "twin.json")
OUT = sys.argv[3] if len(sys.argv) > 3 else os.path.join(SITE, "data", "routes.json")

meta = json.load(open(TWIN))["meta"]
LAT0, LON0 = meta["origin"]; MLAT, MLON = meta["mlat"], meta["mlon"]
cov = meta["cov"]
COV = make_valid(Polygon(list(zip(cov[0::2], cov[1::2])))).buffer(30)

CLASSES = ["motorway", "motorway_link", "trunk", "trunk_link", "primary", "primary_link", "secondary", "secondary_link",
           "tertiary", "tertiary_link", "unclassified", "residential", "living_street", "service", "track", "pedestrian",
           "footway", "path", "cycleway", "steps", "busway"]
DRIVE = set(CLASSES[:14])
WALK = set(CLASSES[4:20])          # no motorways or trunk roads; busways are for buses
MAIN = {"primary", "primary_link", "secondary", "secondary_link", "trunk", "trunk_link"}
ROADS_FOR_NAMES = DRIVE

root = ET.parse(OSM).getroot()
nodes = {}
ways = []
for el in root:
    if el.tag == "node":
        nodes[el.get("id")] = ((float(el.get("lon")) - LON0) * MLON, (float(el.get("lat")) - LAT0) * MLAT)
    elif el.tag == "way":
        ways.append((int(el.get("id")), [n.get("ref") for n in el.findall("nd")], {x.get("k"): x.get("v") for x in el.findall("tag")}))


def num(v):
    m = re.match(r"\s*(\d+(?:\.\d+)?)", v or "")
    return float(m.group(1)) if m else None


inside = {k: COV.contains(Point(v)) for k, v in nodes.items()}
kept = []   # (way id, node refs, tags, walk, drive, oneway)
for wid, nds, t in ways:
    hw = t.get("highway")
    if hw not in CLASSES or t.get("indoor") == "yes" or hw == "corridor":
        continue
    access = t.get("access")
    walk = hw in WALK and t.get("foot") != "no" and (access != "no" or t.get("foot") in ("yes", "designated"))
    drive = hw in DRIVE and access != "no" and t.get("motor_vehicle") != "no" and t.get("motorcar") != "no"
    if not (walk or drive):
        continue
    ow = t.get("oneway")
    oneway = 1 if ow in ("yes", "1", "true") or t.get("junction") == "roundabout" or (hw in ("motorway", "motorway_link") and ow != "no") else -1 if ow == "-1" else 0
    # split where the way leaves the model
    run = []
    for n in nds + [None]:
        if n is not None and n in nodes and inside[n]:
            run.append(n)
            continue
        if len(run) > 1:
            kept.append((wid, run[:] if oneway >= 0 else run[::-1], t, walk, drive, oneway != 0))
        run = []

# graph vertices: way ends and nodes shared by more than one way (or used twice)
use = collections.Counter()
for _, nds, *_ in kept:
    for n in nds:
        use[n] += 1
    use[nds[0]] += 1; use[nds[-1]] += 1

# names: each way's own, and for sidewalks and crossings the street they follow or cross
names, name_ix = [], {}
def nid(n):
    if not n:
        return 0
    if n not in name_ix:
        name_ix[n] = len(names); names.append(n)
    return name_ix[n] + 1

roads = [(LineString([nodes[n] for n in nds]), t["name"]) for _, nds, t, w, d, _ in kept if t.get("highway") in ROADS_FOR_NAMES and t.get("name") and len(nds) > 1]
tree = STRtree([g for g, _ in roads])

def along_name(line, crossing):
    """The named street a sidewalk runs beside (within 30 m, roughly parallel) or a crossing crosses."""
    best, bd = None, 1e9
    if crossing:
        for i in tree.query(line.buffer(3)):
            g, n = roads[i]
            if g.intersects(line):
                return n
        return None
    mid = line.interpolate(0.5, normalized=True)
    a, b = line.interpolate(0.4, normalized=True), line.interpolate(0.6, normalized=True)
    ang = math.atan2(b.y - a.y, b.x - a.x)
    for i in tree.query(mid.buffer(30)):
        g, n = roads[i]
        d = g.distance(mid)
        if d > 30:
            continue
        s = g.project(mid); p0, p1 = g.interpolate(max(0, s - 5)), g.interpolate(min(g.length, s + 5))
        da = abs((math.atan2(p1.y - p0.y, p1.x - p0.x) - ang + math.pi / 2) % math.pi - math.pi / 2)
        if da < math.radians(30) and d < bd:
            best, bd = n, d
    return best


vid = {}
vxy = []
def vertex(n):
    if n not in vid:
        vid[n] = len(vxy); vxy.append(nodes[n])
    return vid[n]

E = []     # a, b, k, mph, f, n, al, g0, gc, osm
P = []     # intermediate points
for wid, nds, t, walk, drive, oneway in kept:
    hw = t["highway"]; k = CLASSES.index(hw)
    f = (1 if walk else 0) | (2 if drive else 0) | (4 if oneway and drive else 0)
    f |= 8 if hw == "steps" else 0
    f |= 16 if t.get("bridge") not in (None, "no") else 0
    f |= 32 if t.get("tunnel") not in (None, "no") or t.get("covered") == "yes" else 0
    f |= 64 if t.get("footway") == "crossing" or t.get("highway") == "crossing" else 0
    f |= 128 if t.get("footway") == "sidewalk" else 0
    f |= 256 if t.get("wheelchair") == "no" else 0
    f |= 512 if hw in MAIN else 0
    f |= 1024 if t.get("service") == "parking_aisle" else 0
    mph = num(t.get("maxspeed")) or 0
    own = nid(t.get("name"))
    al = 0
    if not t.get("name") and (f & (64 | 128)):
        al = nid(along_name(LineString([nodes[n] for n in nds]), bool(f & 64)))
    start = 0
    for i in range(1, len(nds)):
        if i == len(nds) - 1 or use[nds[i]] > 1:
            seg = nds[start:i + 1]
            a, b = vertex(seg[0]), vertex(seg[-1])
            mids = [nodes[n] for n in seg[1:-1]]
            if mids:   # drop points that lie within 0.3 m of the line they sit on
                ls = LineString([nodes[seg[0]]] + mids + [nodes[seg[-1]]]).simplify(0.3)
                mids = list(ls.coords)[1:-1]
            if a != b or mids:
                E.append((a, b, k, int(mph), f, own, al, len(P), len(mids), wid & 0xFFFFFFFF))
                P.extend(mids)
            start = i

dm = lambda v: int(round(v * 10))
xy = np.array([[dm(x), dm(y)] for x, y in vxy], dtype=np.int16)
pts = np.array([[dm(x), dm(y)] for x, y in P], dtype=np.int16).reshape(-1, 2)
Ea = np.array(E, dtype=np.int64)
b64 = lambda a: base64.b64encode(np.ascontiguousarray(a).tobytes()).decode()
out = {
    "v": 1,
    "source": "OpenStreetMap highway ways (Overpass extract of 29 Nov 2026), © OpenStreetMap contributors, ODbL",
    "classes": CLASSES, "names": names, "n_nodes": len(vxy), "n_edges": len(E),
    "nodes": b64(xy), "pts": b64(pts),
    "a": b64(Ea[:, 0].astype(np.uint16)), "b": b64(Ea[:, 1].astype(np.uint16)), "k": b64(Ea[:, 2].astype(np.uint8)),
    "mph": b64(Ea[:, 3].astype(np.uint8)), "f": b64(Ea[:, 4].astype(np.uint16)), "n": b64(Ea[:, 5].astype(np.uint16)),
    "al": b64(Ea[:, 6].astype(np.uint16)), "g0": b64(Ea[:, 7].astype(np.uint32)), "gc": b64(Ea[:, 8].astype(np.uint16)),
    "o": b64(Ea[:, 9].astype(np.uint32)),
}
assert len(vxy) < 65536 and len(names) < 65535
json.dump(out, open(OUT, "w"), separators=(",", ":"))
fl = Ea[:, 4]
print(f"{len(vxy)} nodes, {len(E)} edges, {len(P)} shape points, {len(names)} names;",
      f"walk {int(((fl & 1) > 0).sum())}, drive {int(((fl & 2) > 0).sum())}, steps {int(((fl & 8) > 0).sum())},",
      f"crossings {int(((fl & 64) > 0).sum())}, sidewalks {int(((fl & 128) > 0).sum())},",
      f"sidewalks named by their street {int((((fl & 128) > 0) & (Ea[:, 6] > 0)).sum())}, crossings named {int((((fl & 64) > 0) & (Ea[:, 6] > 0)).sum())}")
