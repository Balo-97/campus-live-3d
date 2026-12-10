"""Terrain, basemap, coverage from the 1 m LiDAR grids (work/lidar_grids.npz) -> work/*.npy, work/basemap_*.jpg."""
import os, pathlib
ROOT = os.environ.get("TWIN_ROOT") or str(pathlib.Path(__file__).resolve().parents[2])   # the Charlotte Twin Project folder
WORK = os.environ.get("TWIN_WEB_WORK") or os.path.join(ROOT, "data", "raw", "lidar_2025", "derived", "web")   # git-ignored cache
SITE = os.path.join(ROOT, "web", "campus_live_3d")
os.makedirs(WORK, exist_ok=True)
import json, numpy as np
from scipy import ndimage as ndi
from PIL import Image

G = np.load(WORK + "/lidar_grids.npz"); meta = json.loads(str(G["meta"]))
X0, Y0, NX, NY = meta["x0"], meta["y0"], meta["nx"], meta["ny"]
ground, bmax, bcnt, vmax, dmax = G["ground"], G["bmax"], G["bcnt"], G["vmax"], G["dmax"]
inten, rcnt, gcnt, acnt = G["inten"], G["rcnt"], G["gcnt"], G["acnt"]

# coverage: any return, gaps closed, enclosed holes (lakes, roofs) filled
cov = ndi.binary_closing(acnt > 0, structure=np.ones((5, 5)), iterations=2)
cov = ndi.binary_fill_holes(cov)
cov = ndi.binary_erosion(cov, iterations=2)          # trim ragged tile edges
# ground filled by nearest valid ground, lightly smoothed
valid = np.isfinite(ground)
ii = ndi.distance_transform_edt(~valid, return_distances=False, return_indices=True)
gfill = ground[ii[0], ii[1]]
gs = ndi.uniform_filter(gfill, 3)
# water: inside coverage, no returns at all, in blobs >= 150 m2
nod = cov & (acnt == 0)
nod = ndi.binary_opening(nod, iterations=1)
lab, n = ndi.label(nod); sizes = ndi.sum(nod, lab, range(1, n + 1))
water = np.isin(lab, 1 + np.flatnonzero(sizes >= 150))
chm = np.nan_to_num(vmax - gfill, nan=0.0)
canopy = chm > 2.5
bld = ndi.binary_closing(bcnt > 0, iterations=1) & ((np.nan_to_num(bmax, nan=-1e9) - gfill) > 2.0) | ((bcnt > 0) & ndi.binary_closing(bcnt > 0, iterations=1))
road = ndi.binary_closing(rcnt > 0, iterations=1)
# intensity normalised, filled
iv = np.isfinite(inten)
p2, p98 = np.percentile(inten[iv], [2, 98])
i_n = np.clip((np.where(iv, inten, np.nan) - p2) / (p98 - p2), 0, 1)
jj = ndi.distance_transform_edt(~iv, return_distances=False, return_indices=True)
i_n = i_n[jj[0], jj[1]]
i_s = ndi.gaussian_filter(i_n, 0.7)
print("intensity p2/p98", p2, p98, "water cells", int(water.sum()), "road cells", int(road.sum()))
np.save(WORK + "/gfill.npy", gfill.astype(np.float32)); np.save(WORK + "/cov.npy", cov); np.save(WORK + "/water.npy", water)
np.save(WORK + "/chm.npy", chm.astype(np.float32)); np.save(WORK + "/road.npy", road); np.save(WORK + "/i_s.npy", i_s.astype(np.float32))

def mix(a, b, t):
    t = t[..., None]; return a * (1 - t) + b * t
def col(h): h = h.lstrip("#"); return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255
grass_d, grass_l = col("#71905a"), col("#b7c98f")
asph_d, asph_l = col("#5d6266"), col("#a9a8a2")
img = mix(grass_d[None, None], grass_l[None, None], np.clip(i_s * 1.15, 0, 1))
paved_w = np.clip((0.40 - i_s) / 0.18, 0, 1)                      # dark returns: asphalt / roofs of sheds
img = mix(img, mix(asph_d[None, None], asph_l[None, None], np.clip(i_s * 1.6, 0, 1)), paved_w * 0.85)
img = mix(img, mix(asph_d[None, None], asph_l[None, None], np.clip(i_s * 1.4, 0, 1)), road.astype(np.float32) * 0.95)
can = ndi.gaussian_filter(canopy.astype(np.float32), 0.8)
cdark, clight = col("#3e5a34"), col("#6b8a4e")
img = mix(img, mix(cdark[None, None], clight[None, None], np.clip(i_s, 0, 1) * 0.6), can * 0.88)
img = mix(img, col("#c4c1b9")[None, None], ndi.gaussian_filter(bld.astype(np.float32), 0.6) * 0.9)
img = mix(img, col("#3f7fb5")[None, None], ndi.gaussian_filter(water.astype(np.float32), 0.8))
# subtle hillshade from the smoothed ground (sun from the north-west)
gy, gx = np.gradient(gs)
nz = 1.0 / np.sqrt(1 + gx * gx + gy * gy); nx_, ny_ = -gx * nz, -gy * nz
L = np.array([-0.5, 0.5, 0.7]); L /= np.linalg.norm(L)
shade = np.clip(nx_ * L[0] + ny_ * L[1] + nz * L[2], 0, 1)
img = img * (0.86 + 0.18 * shade[..., None])
img = np.clip(img, 0, 1)
img[~cov] = col("#2b2f2c")
out = (img[::-1] * 255).astype(np.uint8)                       # row 0 = north
Image.fromarray(out).save(WORK + "/basemap_1m.jpg", quality=86, optimize=True)
Image.fromarray(out).resize((NX // 2, NY // 2), Image.LANCZOS).save(WORK + "/basemap_2m.jpg", quality=86, optimize=True)
Image.fromarray(out).resize((NX // 4, NY // 4), Image.LANCZOS).save(WORK + "/basemap_preview.jpg", quality=80)
print("coverage km2", cov.sum() / 1e6)
