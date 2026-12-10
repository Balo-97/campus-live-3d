"""Build the web data for Campus Live 3D (site/data/*.json) from the Charlotte Twin project data and the LiDAR products.

Local frame used everywhere: x east, y north in metres from the UNCC district origin (35.30639, -80.73333);
x = (lon - lon0) * m_per_deg_lon, y = (lat - lat0) * m_per_deg_lat. Heights are metres NAVD88; the files store them
relative to BASE (150 m) where they are packed as integers.
"""
import os, pathlib
ROOT = os.environ.get("TWIN_ROOT") or str(pathlib.Path(__file__).resolve().parents[2])   # the Charlotte Twin Project folder
WORK = os.environ.get("TWIN_WEB_WORK") or os.path.join(ROOT, "data", "raw", "lidar_2025", "derived", "web")   # git-ignored cache
SITE = os.path.join(ROOT, "web", "campus_live_3d")
os.makedirs(WORK, exist_ok=True)
import base64, json, math, os, shutil, sys, xml.etree.ElementTree as ET
import numpy as np
import pyproj
import rasterio.features as rf
from affine import Affine
from scipy import ndimage as ndi
from shapely.geometry import shape, Polygon, MultiPolygon, LineString, MultiLineString, Point, box, mapping
from shapely.ops import unary_union, linemerge
from shapely.validation import make_valid

UP = ROOT + "/"
OUT = os.path.join(SITE, "data") + "/"
os.makedirs(OUT, exist_ok=True)
LAT0, LON0 = 35.30639, -80.73333
MLAT = 111132.954 - 559.822 * math.cos(2 * math.radians(LAT0)) + 1.175 * math.cos(4 * math.radians(LAT0))
MLON = 111412.84 * math.cos(math.radians(LAT0)) - 93.5 * math.cos(3 * math.radians(LAT0))
BASE = 150.0
G = np.load(WORK + "/lidar_grids.npz"); meta = json.loads(str(G["meta"]))
X0, Y0, NX, NY = meta["x0"], meta["y0"], meta["nx"], meta["ny"]
T = Affine(1, 0, X0, 0, 1, Y0)


def L(lon, lat):
    return ((lon - LON0) * MLON, (lat - LAT0) * MLAT)


def jl(path):
    return json.load(open(UP + path))


def b64(a):
    return base64.b64encode(np.ascontiguousarray(a).tobytes()).decode()


def fl(coords, nd=1):
    return [round(v, nd) for xy in coords for v in xy[:2]]


def loc_geom(g):
    """GeoJSON geometry (lon/lat) -> shapely geometry in the local frame."""
    t = g["type"]
    if t == "Point":
        return Point(L(*g["coordinates"][:2]))
    if t == "LineString":
        return LineString([L(x, y) for x, y, *_ in g["coordinates"]])
    if t == "MultiLineString":
        return MultiLineString([[L(x, y) for x, y, *_ in l] for l in g["coordinates"]])
    if t == "Polygon":
        return Polygon([L(x, y) for x, y, *_ in g["coordinates"][0]], [[L(x, y) for x, y, *_ in h] for h in g["coordinates"][1:]])
    if t == "MultiPolygon":
        return MultiPolygon([Polygon([L(x, y) for x, y, *_ in p[0]], [[L(x, y) for x, y, *_ in h] for h in p[1:]]) for p in g["coordinates"]])
    raise ValueError(t)


def polys(g):
    g = make_valid(g)
    if isinstance(g, Polygon):
        return [g] if not g.is_empty else []
    return [p for p in getattr(g, "geoms", []) if isinstance(p, Polygon) and not p.is_empty] + \
        [q for p in getattr(g, "geoms", []) if isinstance(p, MultiPolygon) for q in p.geoms]


def lines(g):
    if g.is_empty:
        return []
    if isinstance(g, LineString):
        return [g]
    out = []
    for p in getattr(g, "geoms", []):
        out += lines(p)
    return out


def poly_rec(p, nd=1, tol=0.0):
    if tol:
        p = p.simplify(tol, preserve_topology=True)
    return {"r": fl(p.exterior.coords[:-1], nd), "h": [fl(h.coords[:-1], nd) for h in p.interiors if Polygon(h).area > 4]}


# ---------------------------------------------------------------- coverage polygon of the model
cov = np.load(WORK + "/cov.npy")
shapes = [shape(g) for g, v in rf.shapes(cov.astype(np.uint8), mask=cov, transform=T)]
COV = max(shapes, key=lambda p: p.area).simplify(3.0)
COV = Polygon(COV.exterior)
print("coverage polygon", round(COV.area / 1e6, 3), "km2,", len(COV.exterior.coords), "vertices")
gfill = np.load(WORK + "/gfill.npy")


def ground(x, y):
    i = int(np.clip(x - X0, 0, NX - 1)); j = int(np.clip(y - Y0, 0, NY - 1))
    return float(gfill[j, i])


# ---------------------------------------------------------------- terrain + basemap
H = np.load(WORK + "/terrain_5m.npy"); V = np.load(WORK + "/terrain_valid.npy")
enc = np.where(V, np.round((H - BASE) * 100), 0).clip(0, 65535).astype("<u2")
terrain = {"x0": X0, "y0": Y0, "dx": 5, "nx": int(H.shape[1]), "ny": int(H.shape[0]), "z0": BASE, "zs": 0.01, "h": b64(enc),
           "note": "Mecklenburg County LiDAR 2025 ground returns (class 2), 1 m mean, gaps filled, sampled every 5 m; 0 = outside the model"}
for f in ("basemap_1m.jpg", "basemap_2m.jpg"):
    shutil.copy(WORK + "/" + f, OUT + f)
basemap = {"x0": X0, "y0": Y0, "w": NX, "h": NY, "full": "data/basemap_1m.jpg", "small": "data/basemap_2m.jpg",
           "note": "Rendered from the LiDAR 2025 classes (ground, road surface, vegetation, buildings), return intensity and the absence of returns over water; light hillshade"}

# ---------------------------------------------------------------- campus geofence, district views, POIs
gf = jl("data/geofences/uncc_campus.geojson")["features"][0]
CAMPUS = loc_geom(gf["geometry"])
campus = {"name": gf["properties"]["name"], "area_km2": gf["properties"]["area_km2"], "r": fl(CAMPUS.exterior.coords[:-1]),
          "source": "OpenStreetMap way 168664114 (ODbL)"}
dist = jl("data/districts/uncc.json")


def lla(v):
    x, y = L(v[1], v[0]); return [round(x, 1), round(y, 1), round(v[2], 1)]


views = []
for v in dist["views"]:
    views.append({"id": v["id"], "n": v["name"], "c": lla(v["from"]), "t": lla(v["to"])})
pois = []
for f in jl("data/pois/uncc.geojson")["features"]:
    p = f["properties"]; x, y = L(*f["geometry"]["coordinates"])
    pois.append({"id": p["id"], "n": p["label"], "k": p["category"], "x": round(x, 1), "y": round(y, 1),
                 "z": round(ground(x, y) if COV.contains(Point(x, y)) else p.get("ground_msl_m", 200), 1), "d": p.get("subtitle", ""),
                 "in": bool(COV.contains(Point(x, y)))})

# ---------------------------------------------------------------- buildings (LoD1.5 from LiDAR, names from OSM) + info
B = json.load(open(WORK + "/buildings.json"))
named = {f["properties"]["id"]: f["properties"] for f in jl("data/live/uncc_buildings.geojson")["features"]}
em = jl("data/live/uncc_emergency.geojson")
em_b = [f["properties"] for f in em["features"] if f["properties"]["kind"] == "building"]
em_by_osm = {p["osm_id"]: p for p in em_b if p.get("osm_id")}
norm = lambda s: "".join(ch for ch in (s or "").lower() if ch.isalnum())
em_by_name = {norm(p["name"]): p for p in em_b}
decks_fc = jl("data/live/uncc_parking_decks.geojson")
em_decks = {norm(f["properties"]["name"]): f["properties"] for f in em["features"] if f["properties"]["kind"] == "deck"}
KIND = {"University building": "academic", "Residence hall": "housing", "Parking deck": "parking", "Service building": "service",
        "Stadium": "athletics", "Event venue": "athletics", "Pavilion": "athletics", "Police station": "safety", "Fire station": "safety"}
NAME_FIX = {"Holhouser Hall": "Holshouser Hall"}   # OSM misspelling; the hall is named for Gov. James Holshouser (UNC Charlotte housing)
buildings = []
matched_em = 0
for b in B:
    rec = {"src": b["src"], "b": round(b["base"], 2), "p": []}
    for part in b["parts"]:
        rec["p"].append([round(part["top"], 2), fl(part["ring"]), [fl(h) for h in part["holes"]]])
    if b["src"] == "osm":
        p = named[b["id"]]
        rec["n"] = NAME_FIX.get(p["name"], p["name"]); rec["k"] = KIND.get(p["kind"], "other"); rec["kind"] = p["kind"]
        if b["est"]:
            rec["est"] = 1
        info = {"osm": p["source"]}
        if p.get("address"): info["addr"] = p["address"]
        if p.get("levels"): info["lv"] = p["levels"]
        if p.get("short_name"): info["short"] = p["short_name"]
        if p.get("start_date"): info["built"] = p["start_date"]
        fl_ = p.get("flood") or {}
        info["fp"] = [bool(fl_.get("fema")), bool(fl_.get("community"))]
        if p.get("energy"):
            e = p["energy"]; ys = e["years"]
            info["e"] = {"prop": ys[e["latest_year"]].get("property"), "type": e.get("primary_type"), "y0": e["previous_year"], "y1": e["latest_year"],
                         "eui0": ys.get(e["previous_year"], {}).get("eui"), "eui1": ys[e["latest_year"]]["eui"], "chg": e.get("eui_change_pct"),
                         "ghg1": ys[e["latest_year"]].get("ghg_t"), "gfa": ys[e["latest_year"]].get("gfa_sqft")}
        osm_key = p["id"]
        ep = em_by_osm.get(osm_key) or em_by_name.get(norm(p["name"])) or em_by_name.get(norm(p.get("short_name")))
        if ep:
            matched_em += 1
            if ep.get("aeds"): info["aed"] = [f'{a["floor"]}: {a["location"]}' for a in ep["aeds"]]
            if ep.get("assembly"): info["asm"] = ep["assembly"]
            if ep.get("refuge"): info["ref"] = ep["refuge"]
            if ep.get("plans"): info["plan"] = [ep["plans"][0]["url"], ep["plans"][0]["date"]]
            if ep.get("evac_area"): info["ea"] = ep["evac_area"]
            if ep.get("phones_inside"): info["ph"] = ep["phones_inside"]
        dp = em_decks.get(norm(p["name"]))
        if dp:
            if dp.get("phones_inside"): info["ph"] = dp["phones_inside"]
            if dp.get("evac_area"): info["ea"] = dp["evac_area"]
        rec["info"] = info
    buildings.append(rec)
print("buildings", len(buildings), "emergency matched", matched_em)
idx_by_osm = {b["id"]: i for i, b in enumerate(B) if b["src"] == "osm"}

# parking decks -> building index
parking = []
for f in decks_fc["features"]:
    p = f["properties"]; bi = None
    for o in p["osm"]:
        k = ("w" if o.startswith("way") else "r") + o.split("/")[1]
        if k in idx_by_osm: bi = idx_by_osm[k]
    g = loc_geom(f["geometry"]); c = g.centroid
    parking.append({"id": p["id"], "n": p["name"], "lots": [l["code"] for l in p["lots"]], "b": bi, "x": round(c.x, 1), "y": round(c.y, 1),
                    "area": p.get("area_m2"), "osm": "https://www.openstreetmap.org/" + p["osm"][0]})

# ---------------------------------------------------------------- trees: the twin's campus trees + LiDAR context trees
tr = jl("data/live/uncc_trees.json")
cx, cy = L(np.array(tr["lon"]), np.array(tr["lat"]))
ctx = np.load(WORK + "/context_trees.npy")
X = np.r_[cx, ctx[:, 0]]; Y = np.r_[cy, ctx[:, 1]]; Z = np.r_[np.array(tr["ground_msl_m"]), ctx[:, 2]]; Hh = np.r_[np.array(tr["height_m"]), ctx[:, 3]]
keep = np.array([COV.contains(Point(x, y)) for x, y in zip(X, Y)])
ncampus = int(keep[:len(cx)].sum())
X, Y, Z, Hh = X[keep], Y[keep], Z[keep], Hh[keep]
pack = np.empty((len(X), 4), "<i2")
pack[:, 0] = np.round(X * 10); pack[:, 1] = np.round(Y * 10); pack[:, 2] = np.round((Z - BASE) * 100); pack[:, 3] = np.round(Hh * 10)
trees = {"n": int(len(X)), "campus": ncampus, "d": b64(pack), "enc": "int16 x4 per tree: x dm, y dm, ground cm above base, height dm",
         "credit": "Mecklenburg County GIS (LiDAR 2025); campus tree tops from the twin's shade pipeline, the rest found the same way"}
json.dump(trees, open(OUT + "trees.json", "w"), separators=(",", ":"))
print("trees", len(X), "campus", ncampus)

# ---------------------------------------------------------------- water: creeks, lakes (LiDAR water + OSM names), floodplains
creeks = []
for f in jl("data/water/creeks.geojson")["features"]:
    g = loc_geom(f["geometry"])
    if not g.intersects(COV):
        continue
    for ln in lines(g.intersection(COV)):
        if ln.length < 5:
            continue
        creeks.append({"n": f["properties"].get("name"), "k": f["properties"].get("waterway"), "p": fl(ln.coords)})
print("creeks", len(creeks), sorted({c["n"] for c in creeks if c["n"]}))
osm_lakes = []
for f in jl("data/water/lakes.geojson")["features"]:
    g = make_valid(loc_geom(f["geometry"]))
    if g.intersects(COV):
        osm_lakes.append((f["properties"].get("name"), g))
water = np.load(WORK + "/water.npy")
lakes = []
for g, v in rf.shapes(water.astype(np.uint8), mask=water, transform=T):
    p = make_valid(shape(g).buffer(0.6).buffer(-0.6)).simplify(0.8)
    for q in polys(p):
        if q.area < 150:
            continue
        ring = np.array(q.exterior.coords)
        zs = [ground(x, y) for x, y in ring[::max(1, len(ring) // 40)]]
        name = None
        for n_, og in osm_lakes:
            if n_ and og.intersects(q) and og.intersection(q).area > 0.3 * q.area:
                name = n_
        lakes.append({"n": name, "z": round(float(np.percentile(zs, 15)), 2), **poly_rec(q)})
print("lakes", len(lakes), [l["n"] for l in lakes if l["n"]])
fpd = jl("data/water/floodplains_uncc.geojson")
flood = {"fema": [], "community": []}
for f in fpd["features"]:
    g = make_valid(loc_geom(f["geometry"])).intersection(COV)
    for q in polys(g):
        if q.area > 50:
            flood[f["properties"]["layer"]].append(poly_rec(q, tol=1.0))
print("floodplains", {k: len(v) for k, v in flood.items()})

# ---------------------------------------------------------------- gauges
fg = jl("data/water/flood_gauges.json")["gauges"]
storm = jl("data/water/storms/mallard_creek_2020-11-12.json")
gauges = []
for g in fg:
    x, y = L(g["lon"], g["lat"]); inside = bool(COV.contains(Point(x, y)))
    rec = {"id": g["id"], "n": g["label"], "full": g["name"], "x": round(x, 1), "y": round(y, 1), "z": round(ground(x, y) if inside else g["ground_msl_m"], 1), "in": inside}
    if g["id"] == "mallard-creek":
        rec.update({"src": "USGS", "site": g["usgs_site_id"], "nws": g["nws_lid"], "stages": g["stages_ft"], "impacts": g["impacts"], "crests": g["crests"],
                    "notes": g["notes"], "links": ["https://waterdata.usgs.gov/monitoring-location/USGS-0212414900/", "https://water.noaa.gov/gauges/0212414900"],
                    "storm": {"date": "2020-11-12", "step_min": storm["step_min"], "stage": storm["stage_ft"], "flow": storm["flow_cfs"], "facts": storm["facts"]}})
    else:
        rec.update({"src": "FINS", "site": g["fins_site_id"], "code": g["fins_code"], "zero": g["gauge_zero_ft"], "refs": g["references_ft"], "notes": g["notes"],
                    "links": ["https://finslive.mecklenburgcountync.gov/"]})
    gauges.append(rec)
# latest readings: fallback = the twin's own last logged poll (CharlotteTwin/Saved/CharlotteTwin/flood.log, 4 Dec 2026)
readings = json.load(open(os.path.join(SITE, "readings.json"))) if os.path.exists(os.path.join(SITE, "readings.json")) else {
    "mallard-creek": {"t": "2026-12-04T19:30", "stage": 2.68, "flow": 8, "via": "the twin's last poll (flood.log)"},
    "toby-creek-campus": {"t": "2026-12-04T19:36", "stage": 0.64, "trend": "rising", "via": "the twin's last poll (flood.log)"}}
for g in gauges:
    if g["id"] in readings:
        g["last"] = readings[g["id"]]
pk_ = readings.get("parking")
if pk_:
    for p in parking:
        sh = [pk_["lots"][c] for c in p["lots"] if c in pk_["lots"]]
        if sh:
            p["free"] = round(sum(sh) / len(sh), 3); p["t"] = pk_["t"]
            p["sec"] = [[c, pk_["names"].get(c, c), pk_["lots"][c]] for c in p["lots"] if c in pk_["lots"]]

# ---------------------------------------------------------------- flood closures (heavy-rain scenario): closed campus roads inside the FEMA floodplain
net_path = UP + "data/traffic/sumo/uncc_campus/uncc_campus.net.xml"
closed = {e.get("id") for e in ET.parse(UP + "data/traffic/sumo/uncc_campus/scenarios/heavy-rain-flood/closures.add.xml").getroot().iter("closingReroute")}
loc_el = None; edges = {}
for ev, el in ET.iterparse(net_path, events=("start",)):
    if el.tag == "location":
        loc_el = dict(el.attrib)
    elif el.tag == "edge" and el.get("id") in closed:
        shp = el.get("shape")
        if not shp:
            ln = el.find("lane")
            shp = ln.get("shape") if ln is not None else None
        edges[el.get("id")] = (el.get("name"), shp)
off = [float(v) for v in loc_el["netOffset"].split(",")]
utm = pyproj.Transformer.from_crs("+proj=utm +zone=17 +ellps=WGS84 +datum=WGS84 +units=m +no_defs", 4326, always_xy=True)
fema = unary_union([Polygon(fl2) for fl2 in []]) if False else unary_union([make_valid(loc_geom(f["geometry"])) for f in fpd["features"] if f["properties"]["layer"] == "fema"])
by_name = {}
for eid, (name, shp) in edges.items():
    if not shp:
        # internal lanes keep the shape on the lane element; parse again lazily below
        continue
    pts = [tuple(map(float, p.split(",")))[:2] for p in shp.split()]
    lon, lat = utm.transform([p[0] - off[0] for p in pts], [p[1] - off[1] for p in pts])
    ln = LineString([L(a, b) for a, b in zip(lon, lat)])
    by_name.setdefault(name or "Campus road", []).append(ln)
closures = []
for name, segs in by_name.items():
    merged = linemerge(unary_union(segs)) if len(segs) > 1 else segs[0]
    for ln in lines(merged):
        if ln.length < 4:
            continue
        a, b = ln.coords[0], ln.coords[-1]
        wet = ln.intersection(fema)
        closures.append({"n": name, "p": fl(ln.coords), "ends": [[round(a[0], 1), round(a[1], 1)], [round(b[0], 1), round(b[1], 1)]], "len": round(ln.length),
                         "wet": round(wet.length)})
print("closures", [(c["n"], c["len"]) for c in closures])

# ---------------------------------------------------------------- bridge decks (LiDAR class 17)
dmax = G["dmax"]
deck = np.isfinite(dmax) & ((np.nan_to_num(dmax, nan=-1e9) - gfill) > 1.5)
deck = ndi.binary_closing(deck, iterations=2)
lab, n = ndi.label(deck, structure=np.ones((3, 3)))
dmf = np.where(np.isfinite(dmax), dmax, np.nan)
bridges = []
for k, sl in enumerate(ndi.find_objects(lab), start=1):
    sub = lab[sl] == k
    if sub.sum() < 30:
        continue
    vals = dmf[sl][sub]; vals = vals[np.isfinite(vals)]
    top = float(np.median(vals))
    tw = T * Affine.translation(sl[1].start, sl[0].start)
    for g, v in rf.shapes(sub.astype(np.uint8), mask=sub, transform=tw, connectivity=8):
        q = shape(g).simplify(0.8, preserve_topology=True)
        if q.area >= 30:
            bridges.append({"t": round(top, 2), **poly_rec(q)})
print("bridge decks", len(bridges))

# ---------------------------------------------------------------- emergency
phones, sirens, shelters, areas, police = [], [], [], [], None
for f in em["features"]:
    p = f["properties"]; k = p["kind"]
    if k == "evac_area":
        g = loc_geom(f["geometry"]); lx, ly = L(*p["label_at"])
        areas.append({"n": p["name"], "x": round(lx, 1), "y": round(ly, 1), **poly_rec(g, tol=0.5)})
        continue
    if f["geometry"]["type"] != "Point":
        continue
    x, y = L(*f["geometry"]["coordinates"][:2])
    if not COV.contains(Point(x, y)):
        continue
    z = p.get("ground_msl_m") or ground(x, y)
    if k == "phone":
        phones.append([round(x, 1), round(y, 1), round(z, 2), 1 if p.get("phone_type") == "Yellow Box" else 0, p.get("near") or ""])
    elif k == "siren":
        sirens.append({"x": round(x, 1), "y": round(y, 1), "z": round(z, 2), "t": p.get("siren_type"), "osm": p.get("osm")})
    elif k == "shelter":
        shelters.append({"x": round(x, 1), "y": round(y, 1), "z": round(z, 2), "t": p.get("shelter_type"), "osm": p.get("osm")})
    elif k == "police":
        police = {"n": p["name"], "x": round(x, 1), "y": round(y, 1), "z": round(z, 2), "where": p.get("where"), "call": p.get("call")}
emp = em["properties"]
emergency = {"phones": phones, "sirens": sirens, "shelters": shelters, "areas": areas, "police": police,
             "counts": {"outdoor": emp["phones_outdoor"], "in_buildings": emp["phones_in_buildings"], "in_decks": emp["phones_in_decks"],
                        "aeds": emp["aeds_placed"], "aed_buildings": emp["aed_buildings"], "plans": emp["plan_buildings"]},
             "shelter_note": emp["shelter_note"]}
print("emergency phones", len(phones), "sirens", len(sirens), "shelters", len(shelters), "areas", len(areas))

# ---------------------------------------------------------------- Blue Line: paths in the model, stations, trips, vehicles
mo = jl("data/transit/blue_line_motion.json"); hts = jl("data/transit/blue_line_heights.json")
BOX = box(X0 - 150, Y0 - 150, X0 + NX + 150, Y0 + NY + 150)
paths = []
for p, hp in zip(mo["paths"], hts["paths"]):
    pts = np.array(p["points"]); xs, ys = L(pts[:, 0], pts[:, 1]); s = pts[:, 2]
    inside = np.array([COV.buffer(15).contains(Point(a, b)) for a, b in zip(xs, ys)])
    s_in = s[inside]; s0, s1 = float(s_in.min()), float(s_in.max())
    S = np.arange(math.floor(s0 / 5) * 5, s1 + 5, 5.0)
    px, py = np.interp(S, s, xs), np.interp(S, s, ys)
    zd = np.array(hp["z_dm"], float) / 10; pz = np.interp(S / hts["step_m"], np.arange(len(zd)), zd)
    st = [[s_["kind"][0], s_["s0"], s_["s1"]] for s_ in mo["structures"] if s_["direction_id"] == p["direction_id"] and s_["s1"] >= S[0] and s_["s0"] <= S[-1]]
    paths.append({"d": p["direction_id"], "head": p["headsign"], "s0": float(S[0]), "ds": 5.0, "n": len(S),
                  "x": b64(np.round(px * 10).astype("<i2")), "y": b64(np.round(py * 10).astype("<i2")), "z": b64(np.round((pz - BASE) * 100).astype("<u2")),
                  "st": st})
stations = []
sg = {f["properties"]["id"]: f for f in jl("data/transit/lynx_blue_stations.geojson")["features"]}
for i, s_ in enumerate(mo["stations"]):
    f = sg[s_["id"]]; x, y = L(*f["geometry"]["coordinates"])
    stations.append({"id": s_["id"], "n": s_["label"], "s": s_["s"], "x": round(x, 1), "y": round(y, 1), "in": bool(COV.buffer(-20).contains(Point(x, y)))})
trips = [[t["direction_id"], t["start_s"], t["end_s"], t["stops"], t["legs"], t["trip_id"], t["block_id"]] for t in mo["trips"]]
vehicles = [[v["block_id"], v["trips"], v["layovers"], v["start_s"], v["end_s"]] for v in mo["vehicles"]]
trains = {"line": mo["line"], "service": "weekday", "service_ids": mo["service_ids"], "feed": mo["feed"], "model": mo["model"],
          "paths": paths, "stations": stations, "trips": trips, "vehicles": vehicles,
          "heads": [mo["paths"][0]["headsign"], mo["paths"][1]["headsign"]], "car_m": 28.0, "gap_m": 0.6, "cars": 2,
          "checks": {"peak": mo["checks"]["peak_trains_in_service"], "in_service": mo["checks"]["trains_in_service"]},
          "credit": "CATS GTFS (weekday service, feed valid 25 Nov 2026 to 31 Jan 2027); track paths (c) OpenStreetMap contributors; heights USGS 3DEP"}
json.dump(trains, open(OUT + "trains.json", "w"), separators=(",", ":"))
print("rail paths", [(p["d"], p["s0"], p["n"]) for p in paths], "stations in model", [s["n"] for s in stations if s["in"]])

# ---------------------------------------------------------------- shade on walkways
sh = jl("data/live/uncc_shade.json"); pc = sh["pieces"]
ax, ay = L(np.array(pc["lon0"]), np.array(pc["lat0"])); bx, by = L(np.array(pc["lon1"]), np.array(pc["lat1"]))
pk = np.empty((pc["n"], 7), "<i2")
pk[:, 0] = np.round(ax * 10); pk[:, 1] = np.round(ay * 10); pk[:, 2] = np.round(bx * 10); pk[:, 3] = np.round(by * 10)
pk[:, 4] = np.round((np.array(pc["msl0"]) - BASE) * 100); pk[:, 5] = np.round((np.array(pc["msl1"]) - BASE) * 100); pk[:, 6] = np.array(pc["way"])
ways = [[w["name"], w.get("along"), w["kind"], w["length_m"], int(w["covered"]), int(w["bridge"])] for w in sh["ways"]]
shade = {"n": pc["n"], "months": sh["meta"]["months"], "hours": sh["meta"]["hours"], "day": sh["meta"]["day"], "leaf_on": sh["meta"]["leaf_on"],
         "pieces": b64(pk), "enc": "int16 x7 per piece: x0, y0, x1, y1 (dm), z0, z1 (cm above base), way index",
         "shade": pc["shade"], "shade_enc": sh["meta"]["encoding"], "ways": ways, "sun": sh["meta"]["sun"], "method": sh["meta"]["method"],
         "credit": "Mecklenburg County GIS (LiDAR 2025, summer 2026 aerial); walkways (c) OpenStreetMap contributors"}
json.dump(shade, open(OUT + "shade.json", "w"), separators=(",", ":"))
print("shade pieces", pc["n"], "ways", len(ways))

# ---------------------------------------------------------------- traffic playback (weekday morning, simulated)
tf = jl("data/traffic/uncc_campus_weekday_am.json")
olon, olat = tf["encoding"]["origin_lonlat"]
agents = []
for k, colr, ts, lons, lats, zs in tf["agents"]:
    lon = olon + np.cumsum(lons) * 1e-6; lat = olat + np.cumsum(lats) * 1e-6
    x, y = L(lon, lat)
    xd = np.round(x * 10).astype(np.int64); yd = np.round(y * 10).astype(np.int64)
    agents.append([k, colr, ts, np.diff(xd, prepend=0).tolist(), np.diff(yd, prepend=0).tolist(), zs])
traffic = {"window_s": tf["window_s"], "service": tf["service"], "kinds": tf["kinds"], "counts": tf["counts"], "stats": {"agents": tf["stats"]["agents"],
           "peak_cars_inside": tf["stats"]["peak_cars_inside"], "peak_pedestrians_inside": tf["stats"]["peak_pedestrians_inside"]},
           "enc": "agent = [kind, colour, times (ds after window start, delta), x (dm, delta), y (dm, delta), z (dm above sea level, delta)]",
           "demand": tf["demand_assumptions"], "agents": agents, "credit": "SUMO simulation on OpenStreetMap data (ODbL); uncalibrated demand"}
json.dump(traffic, open(OUT + "traffic.json", "w"), separators=(",", ":"))
print("traffic agents", len(agents))

# ---------------------------------------------------------------- core file
core = {"v": 1, "meta": {"title": "Campus Live 3D: UNC Charlotte Campus Twin", "origin": [LAT0, LON0], "mlat": MLAT, "mlon": MLON, "base": BASE,
        "built": "2026-12-09", "extent": [X0, Y0, X0 + NX, Y0 + NY], "weather": readings.get("weather"), "cov": fl(COV.exterior.coords[:-1], 1)},
        "terrain": terrain, "basemap": basemap, "campus": campus, "views": views, "pois": pois, "buildings": buildings, "parking": parking,
        "creeks": creeks, "lakes": lakes, "bridges": bridges, "flood": flood, "gauges": gauges, "closures": closures, "emergency": emergency}
json.dump(core, open(OUT + "twin.json", "w"), separators=(",", ":"))
for f in sorted(os.listdir(OUT)):
    print("%-18s %8.1f KB" % (f, os.path.getsize(OUT + f) / 1024))
