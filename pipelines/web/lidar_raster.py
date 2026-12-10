"""Rasterise the county's LiDAR 2025 tiles to 1 m grids in the twin's local frame.

Local frame: x east, y north in metres from the UNCC district origin (35.30639, -80.73333),
x = (lon - lon0) * m_per_deg_lon, y = (lat - lat0) * m_per_deg_lat (same as tools/build_web.py).
Writes work/lidar_grids.npz: ground (mean of class 2), bmax (highest class 6), bcnt, vmax (highest class 3-5),
dmax (highest class 17 bridge deck), all metres NAVD88; NaN where empty.
"""
import os, pathlib
ROOT = os.environ.get("TWIN_ROOT") or str(pathlib.Path(__file__).resolve().parents[2])   # the Charlotte Twin Project folder
WORK = os.environ.get("TWIN_WEB_WORK") or os.path.join(ROOT, "data", "raw", "lidar_2025", "derived", "web")   # git-ignored cache
SITE = os.path.join(ROOT, "web", "campus_live_3d")
os.makedirs(WORK, exist_ok=True)
import glob, json, math, time
import numpy as np, laspy, pyproj

LAT0, LON0 = 35.30639, -80.73333
MLAT = 111132.954 - 559.822 * math.cos(2 * math.radians(LAT0)) + 1.175 * math.cos(4 * math.radians(LAT0))
MLON = 111412.84 * math.cos(math.radians(LAT0)) - 93.5 * math.cos(3 * math.radians(LAT0))
FT = 0.3048006096012192
X0, Y0, NX, NY = -1660.0, -1090.0, 3070, 2370          # grid: cell (i, j) covers x0+i .. x0+i+1

tiles = sorted(glob.glob(os.path.join(ROOT, "data", "raw", "lidar_2025", "*.laz")))
tr = pyproj.Transformer.from_crs(6543, 4326, always_xy=True)
# affine fit State Plane ftUS -> local metres over the block
MINX = MINY = 1e12; MAXX = MAXY = -1e12
for f in tiles:
    with laspy.open(f) as r:
        MINX = min(MINX, r.header.mins[0]); MINY = min(MINY, r.header.mins[1]); MAXX = max(MAXX, r.header.maxs[0]); MAXY = max(MAXY, r.header.maxs[1])
xs, ys = np.meshgrid(np.linspace(MINX, MAXX, 31), np.linspace(MINY, MAXY, 31))
gx, gy = xs.ravel(), ys.ravel()
lon, lat = tr.transform(gx, gy)
lx, ly = (np.asarray(lon) - LON0) * MLON, (np.asarray(lat) - LAT0) * MLAT
A = np.c_[gx, gy, np.ones_like(gx)]
cx, res_x, *_ = np.linalg.lstsq(A, lx, rcond=None)
cy, res_y, *_ = np.linalg.lstsq(A, ly, rcond=None)
err = np.hypot(A @ cx - lx, A @ cy - ly)
print("affine max error m:", err.max())

gsum = np.zeros(NX * NY, np.float64); gcnt = np.zeros(NX * NY, np.int32)
bmax = np.full(NX * NY, -np.inf, np.float32); bcnt = np.zeros(NX * NY, np.int32)
vmax = np.full(NX * NY, -np.inf, np.float32); dmax = np.full(NX * NY, -np.inf, np.float32)
isum = np.zeros(NX * NY, np.float64); icnt = np.zeros(NX * NY, np.int32); rcnt = np.zeros(NX * NY, np.int32); acnt = np.zeros(NX * NY, np.int32)
for f in tiles:
    t = time.time()
    las = laspy.read(f)
    X = np.asarray(las.x); Y = np.asarray(las.y); Z = (np.asarray(las.z) * FT).astype(np.float32)
    C = np.asarray(las.classification); I = np.asarray(las.intensity).astype(np.float32)
    x = cx[0] * X + cx[1] * Y + cx[2]; y = cy[0] * X + cy[1] * Y + cy[2]
    i = np.floor(x - X0).astype(np.int64); j = np.floor(y - Y0).astype(np.int64)
    ok = (i >= 0) & (i < NX) & (j >= 0) & (j < NY)
    idx = j * NX + i
    m = ok & (C == 2)
    gsum += np.bincount(idx[m], weights=Z[m], minlength=NX * NY); gcnt += np.bincount(idx[m], minlength=NX * NY).astype(np.int32)
    m = ok & (C == 6); np.maximum.at(bmax, idx[m], Z[m]); bcnt += np.bincount(idx[m], minlength=NX * NY).astype(np.int32)
    m = ok & ((C == 3) | (C == 4) | (C == 5)); np.maximum.at(vmax, idx[m], Z[m])
    m = ok & (C == 17); np.maximum.at(dmax, idx[m], Z[m])
    m = ok & ((C == 2) | (C == 11)); isum += np.bincount(idx[m], weights=I[m], minlength=NX * NY); icnt += np.bincount(idx[m], minlength=NX * NY).astype(np.int32)
    m = ok & (C == 11); rcnt += np.bincount(idx[m], minlength=NX * NY).astype(np.int32)
    m = ok & (C != 7) & (C != 18); acnt += np.bincount(idx[m], minlength=NX * NY).astype(np.int32)
    print(f.split("/")[-1], len(X), "pts %.1fs" % (time.time() - t), flush=True)
    del las, X, Y, Z, C, I, x, y, i, j, idx, ok, m
ground = np.where(gcnt > 0, gsum / np.maximum(gcnt, 1), np.nan).astype(np.float32)
for a in (bmax, vmax, dmax): a[~np.isfinite(a)] = np.nan
np.savez_compressed(WORK + "/lidar_grids.npz", ground=ground.reshape(NY, NX), bmax=bmax.reshape(NY, NX), bcnt=bcnt.reshape(NY, NX),
                    vmax=vmax.reshape(NY, NX), dmax=dmax.reshape(NY, NX), inten=np.where(icnt > 0, isum / np.maximum(icnt, 1), np.nan).astype(np.float32).reshape(NY, NX), rcnt=rcnt.reshape(NY, NX), gcnt=gcnt.reshape(NY, NX), acnt=acnt.reshape(NY, NX), meta=np.array(json.dumps({"x0": X0, "y0": Y0, "nx": NX, "ny": NY, "cell": 1.0, "affine_x": list(cx), "affine_y": list(cy)})))
print("ground cells", int((gcnt > 0).sum()), "building cells", int((bcnt > 0).sum()))
