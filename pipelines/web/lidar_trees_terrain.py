"""Context trees (LiDAR tree tops outside the campus, where the twin's own tree file has none) and the 5 m terrain grid."""
import os, pathlib
ROOT = os.environ.get("TWIN_ROOT") or str(pathlib.Path(__file__).resolve().parents[2])   # the Charlotte Twin Project folder
WORK = os.environ.get("TWIN_WEB_WORK") or os.path.join(ROOT, "data", "raw", "lidar_2025", "derived", "web")   # git-ignored cache
SITE = os.path.join(ROOT, "web", "campus_live_3d")
os.makedirs(WORK, exist_ok=True)
import json, math, numpy as np
from scipy import ndimage as ndi
from shapely.geometry import Polygon
import rasterio.features as rf
from affine import Affine
G = np.load(WORK + "/lidar_grids.npz"); meta = json.loads(str(G["meta"]))
X0, Y0, NX, NY = meta["x0"], meta["y0"], meta["nx"], meta["ny"]
LAT0, LON0 = 35.30639, -80.73333
MLAT = 111132.954 - 559.822 * math.cos(2 * math.radians(LAT0)) + 1.175 * math.cos(4 * math.radians(LAT0))
MLON = 111412.84 * math.cos(math.radians(LAT0)) - 93.5 * math.cos(3 * math.radians(LAT0))
T = Affine(1, 0, X0, 0, 1, Y0)
gfill = np.load(WORK + "/gfill.npy"); cov = np.load(WORK + "/cov.npy"); chm = np.load(WORK + "/chm.npy")
bcnt = G["bcnt"]
gf = json.load(open(ROOT + "/data/geofences/uncc_campus.geojson"))["features"][0]["geometry"]["coordinates"][0]
campus = Polygon([((x - LON0) * MLON, (y - LAT0) * MLAT) for x, y in gf])
C = rf.rasterize([(campus.buffer(-2), 1)], out_shape=(NY, NX), transform=T, dtype="uint8") > 0
cs = ndi.gaussian_filter(chm, 1.0)
mx = ndi.maximum_filter(cs, size=5)
cand = (cs == mx) & (cs >= 6.0) & cov & ~C & (bcnt == 0)
js, iz = np.nonzero(cand); hs = chm[js, iz]
order = np.argsort(-hs); js, iz, hs = js[order], iz[order], hs[order]
cell = 4.0; occ = {}
keep = []
for j, i, h in zip(js, iz, hs):
    r = 1 + 0.12 * h
    cx, cy = int(i // cell), int(j // cell); ok = True
    for dx in (-2, -1, 0, 1, 2):
        for dy in (-2, -1, 0, 1, 2):
            for (pj, pi) in occ.get((cx + dx, cy + dy), ()):
                if (pi - i) ** 2 + (pj - j) ** 2 < r * r: ok = False; break
            if not ok: break
        if not ok: break
    if ok:
        occ.setdefault((cx, cy), []).append((j, i)); keep.append((i, j, h))
keep = np.array(keep)
x = X0 + keep[:, 0] + 0.5; y = Y0 + keep[:, 1] + 0.5; h = keep[:, 2]
z = gfill[keep[:, 1].astype(int), keep[:, 0].astype(int)]
np.save(WORK + "/context_trees.npy", np.c_[x, y, z, h].astype(np.float32))
print("context trees", len(x), "max h", h.max())
# terrain: 5 m grid, block mean of the filled ground around each node
DX = 5
nx, ny = NX // DX + 1, NY // DX + 1
sm = ndi.uniform_filter(gfill, size=DX)
covs = ndi.binary_erosion(cov, iterations=1)
H = np.zeros((ny, nx), np.float32); V = np.zeros((ny, nx), bool)
for j in range(ny):
    jj = min(j * DX, NY - 1)
    for_i = np.minimum(np.arange(nx) * DX, NX - 1)
    H[j] = sm[jj, for_i]; V[j] = covs[jj, for_i]
np.save(WORK + "/terrain_5m.npy", H); np.save(WORK + "/terrain_valid.npy", V)
print("terrain", nx, ny, "valid", V.sum(), "z range", H[V].min(), H[V].max())
