"""LoD1.5 building blocks: OSM footprints (named campus buildings) or LiDAR footprints, split into height parts.
Writes work/buildings.json: [{src, osm, name, base, parts:[{top, ring:[[x,y]...], holes:[...]}]}] in the local frame."""
import os, pathlib
ROOT = os.environ.get("TWIN_ROOT") or str(pathlib.Path(__file__).resolve().parents[2])   # the Charlotte Twin Project folder
WORK = os.environ.get("TWIN_WEB_WORK") or os.path.join(ROOT, "data", "raw", "lidar_2025", "derived", "web")   # git-ignored cache
SITE = os.path.join(ROOT, "web", "campus_live_3d")
os.makedirs(WORK, exist_ok=True)
import json, math, numpy as np
from scipy import ndimage as ndi
import rasterio.features as rf
from affine import Affine
from shapely.geometry import shape, Polygon, MultiPolygon, mapping
from shapely.ops import unary_union
from shapely.validation import make_valid

G = np.load(WORK + "/lidar_grids.npz"); meta = json.loads(str(G["meta"]))
X0, Y0, NX, NY = meta["x0"], meta["y0"], meta["nx"], meta["ny"]
LAT0, LON0 = 35.30639, -80.73333
MLAT = 111132.954 - 559.822 * math.cos(2 * math.radians(LAT0)) + 1.175 * math.cos(4 * math.radians(LAT0))
MLON = 111412.84 * math.cos(math.radians(LAT0)) - 93.5 * math.cos(3 * math.radians(LAT0))
loc = lambda lon, lat: ((lon - LON0) * MLON, (lat - LAT0) * MLAT)
T = Affine(1, 0, X0, 0, 1, Y0)
bmax, bcnt = G["bmax"], G["bcnt"]
gfill = np.load(WORK + "/gfill.npy"); cov = np.load(WORK + "/cov.npy")
gs = ndi.uniform_filter(gfill, 5)

hb = np.nan_to_num(bmax - gfill, nan=-99)
B = (bcnt > 0) & (hb > 2.2)
B = ndi.binary_closing(B, iterations=1)
lab, n = ndi.label(B, structure=np.ones((3, 3)))
sz = ndi.sum(B, lab, range(1, n + 1))
B = np.isin(lab, 1 + np.flatnonzero(sz >= 25))
holes = ~B; hl, hn = ndi.label(holes); hs = ndi.sum(holes, hl, range(1, hn + 1))
B |= np.isin(hl, 1 + np.flatnonzero(hs < 25))
# roof elevation, filled within buildings
R = np.where((bcnt > 0) & (hb > 1.0), bmax, np.nan)
rv = np.isfinite(R)
ii = ndi.distance_transform_edt(~rv, return_distances=False, return_indices=True)
Rf = R[ii[0], ii[1]]
Rs = ndi.median_filter(Rf, size=5)

# OSM named footprints
fc = json.load(open(ROOT + "/data/live/uncc_buildings.geojson"))
def to_local(geom):
    def ring(r): return [loc(x, y) for x, y in r]
    if geom["type"] == "Polygon": return Polygon(ring(geom["coordinates"][0]), [ring(h) for h in geom["coordinates"][1:]])
    return MultiPolygon([Polygon(ring(p[0]), [ring(h) for h in p[1:]]) for p in geom["coordinates"]])
osm = []
for f in fc["features"]:
    g = make_valid(to_local(f["geometry"]))
    osm.append((f, g))
O = np.zeros((NY, NX), np.int32)
for k, (f, g) in enumerate(osm):
    O = np.where(rf.rasterize([(mapping(g), k + 1)], out_shape=(NY, NX), transform=T, all_touched=True, dtype="int32") > 0, k + 1, O)
Od = ndi.binary_dilation(O > 0, iterations=3)

def parts_of(region, base, min_area, single=False):
    """Split a building's cells into height bands; return [(polygon, top)]."""
    ys, xs = np.nonzero(region)
    j0, j1, i0, i1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    reg = region[j0:j1, i0:i1]; rs = Rs[j0:j1, i0:i1]; rf_ = Rf[j0:j1, i0:i1]
    if single or reg.sum() < 400:
        band = np.where(reg, 1, 0).astype(np.int32)
    else:
        band = np.where(reg, np.round((rs - base) / 3.0).astype(np.int32) + 1000, 0)
        for _ in range(4):                                  # merge small band regions into their neighbours
            changed = False
            for v in np.unique(band[reg]):
                lab, n = ndi.label(band == v)
                for k in range(1, n + 1):
                    m = lab == k
                    if m.sum() >= min_area: continue
                    ring = ndi.binary_dilation(m, iterations=1) & ~m & reg
                    if not ring.any(): continue
                    vals, cnt = np.unique(band[ring], return_counts=True)
                    band[m] = vals[np.argmax(cnt)]; changed = True
            if not changed: break
    out = []
    tw = T * Affine.translation(i0, j0)
    for geom, v in rf.shapes(band.astype(np.int32), mask=reg, transform=tw, connectivity=8):
        p = shape(geom)
        if p.area < 8: continue
        m = (band == v) & reg
        mm = rf.rasterize([(geom, 1)], out_shape=band.shape, transform=tw, dtype="uint8") > 0
        cells = rf_[mm & m] if (mm & m).any() else rf_[m]
        top = float(np.percentile(cells, 60)) if single else float(np.median(cells))
        out.append((p, top))
    return out

def rings(poly, tol):
    p = poly.simplify(tol, preserve_topology=True)
    p = make_valid(p)
    polys = [p] if isinstance(p, Polygon) else [g for g in getattr(p, "geoms", []) if isinstance(g, Polygon)]
    res = []
    for q in polys:
        if q.area < 6: continue
        ext = [(round(x, 2), round(y, 2)) for x, y in q.exterior.coords[:-1]]
        hol = [[(round(x, 2), round(y, 2)) for x, y in h.coords[:-1]] for h in q.interiors if Polygon(h).area >= 10]
        if len(ext) >= 3: res.append((ext, hol))
    return res

def base_of(region):
    ringm = ndi.binary_dilation(region, iterations=3) & ~region
    vals = gs[ringm] if ringm.any() else gs[region]
    return float(np.percentile(vals, 8))

out = []
# 1) OSM buildings
for k, (f, g) in enumerate(osm):
    p = f["properties"]; reg = (O == k + 1)
    if not reg.any(): continue
    base = base_of(reg)
    lid = reg & B
    if lid.sum() < 0.25 * reg.sum():                       # no LiDAR roof here: one block from OSM tags or a default
        lv = p.get("levels"); h = p.get("height_m") or (float(lv) * 3.6 + 1 if lv else 9.0)
        parts = [(g, base + h)]; est = True
    else:
        area = reg.sum(); parts = parts_of(reg, base, max(40, 0.03 * area), single=area < 500); est = False
        clipped = []
        for poly, top in parts:
            q = make_valid(poly.intersection(g))
            if q.area >= 6: clipped.append((q, top))
        # footprint area not covered by any part (edge slivers): give it the lowest part's top
        cov_u = unary_union([q for q, _ in clipped]) if clipped else Polygon()
        rest = make_valid(g.difference(cov_u.buffer(0.01)))
        if rest.area > 4 and clipped:
            low = min(t for _, t in clipped); clipped.append((rest, low))
        parts = clipped
    rec = {"src": "osm", "id": p["id"], "name": p["name"], "base": round(base, 2), "est": est, "parts": []}
    for poly, top in parts:
        for ext, hol in rings(poly, 0.35):
            rec["parts"].append({"top": round(top, 2), "ring": ext, "holes": hol})
    if rec["parts"]: out.append(rec)
# 2) LiDAR-only buildings (outside the OSM footprints)
L = B & ~Od & cov
lab, n = ndi.label(L, structure=np.ones((3, 3)))
objs = ndi.find_objects(lab)
cnt = 0
for k, sl in enumerate(objs, start=1):
    if sl is None: continue
    sub = lab[sl] == k
    if sub.sum() < 30: continue
    reg = np.zeros((NY, NX), bool); reg[sl] = sub
    base = base_of(reg)
    if float(np.median(Rf[reg])) - base < 2.5: continue
    parts = parts_of(reg, base, 40, single=sub.sum() < 600)
    rec = {"src": "lidar", "id": "L%d" % k, "name": None, "base": round(base, 2), "est": False, "parts": []}
    for poly, top in parts:
        for ext, hol in rings(poly, 0.7):
            rec["parts"].append({"top": round(top, 2), "ring": ext, "holes": hol})
    if rec["parts"]: out.append(rec); cnt += 1
json.dump(out, open(WORK + "/buildings.json", "w"))
nparts = sum(len(b["parts"]) for b in out); nv = sum(len(p["ring"]) for b in out for p in b["parts"])
print("osm", sum(b["src"] == "osm" for b in out), "estimated", sum(b["est"] for b in out), "lidar", cnt, "parts", nparts, "vertices", nv)
