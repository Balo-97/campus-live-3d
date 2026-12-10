"""Simulations for Campus Live 3D: the twin's what-if scenarios and their SUMO playbacks, packed for the browser.

Input : data/scenarios/<n>_<id>.json            scenario definitions (schema charlotte-twin-scenario/1)
        data/traffic/scenarios/*.json.gz        their playbacks (pipelines/traffic/campus_scenarios.py)
        data/live/football_gameday.json         campus entrances and Phillips Road (game day)
        <site>/data/traffic.json                the weekday-morning playback the page already has (build_web.py)
Output: <site>/data/scenarios/index.json        what the Simulations panel lists and plays
        <site>/data/scenarios/<id>.json         each scenario's playback, packed (below)
Usage : python3 pipelines/web/build_scenarios.py [project folder] [site folder]   (defaults: this project, web/campus_live_3d)

Packing. A playback keeps only what the scenario's clock shows: from its start to its end, without a stretch the
clock skips (a timeline jump_to), plus the one point on either side that an agent moving through the edge needs.
Every number stays the integer the source has (deciseconds, microdegrees, decimetres), delta-coded per agent as in
the source, and is written as text: a variable-length integer in base64url characters, five bits a character, the
sixth bit set when another character follows; signed numbers zigzag-coded. Fields:
  kc  one character per agent, kind * 4 + colour ('0' to '7'; kind 0 car, 1 pedestrian)
  np  points per agent
  t   deciseconds after the playback window start (an agent's first point counts from the start)
  x y longitude and latitude in microdegrees (an agent's first point from origin_lonlat)
  z   decimetres above sea level
"""
import datetime, glob, gzip, json, os, pathlib, sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("TWIN_ROOT") or str(pathlib.Path(__file__).resolve().parents[2])   # the Charlotte Twin Project folder
SITE = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "web", "campus_live_3d")
OUT = os.path.join(SITE, "data", "scenarios")
os.makedirs(OUT, exist_ok=True)

A64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
def _code(v):
    s = []
    while v >= 32:
        s.append(A64[32 | (v & 31)]); v >>= 5
    s.append(A64[v]); return "".join(s)
CODE = [_code(v) for v in range(1 << 15)]
def enc(vals, signed):
    out = []
    for v in vals:
        if signed:
            v = 2 * v if v >= 0 else -2 * v - 1
        out.append(CODE[v] if v < 32768 else _code(v))
    return "".join(out)

sec = lambda hm: int(hm[:2]) * 3600 + int(hm[3:5]) * 60
hhmm = lambda s: f"{int(s) // 3600:02d}:{int(s) % 3600 // 60:02d}"

def shown(S):
    """The stretches of the day the scenario's clock shows, in seconds after midnight."""
    a, b = sec(S["clock"]["start"]), sec(S["clock"]["end"])
    cuts = sorted((sec(e["at"]), sec(e["jump_to"])) for e in S.get("timeline") or [] if e.get("jump_to"))
    out, x = [], a
    for at, to in cuts:
        if a <= at < to <= b:
            out.append([x, at]); x = to
    out.append([x, b]); return out

def pack(T, spans):
    w0 = T["window_s"][0]
    V = [(a - w0, b - w0) for a, b in spans]                     # seconds after the window start
    vis = lambda t: any(a <= t <= b for a, b in V)
    kc, np_, tq, xq, yq, zq = [], [], [], [], [], []
    kept_pts, kept = 0, {0: 0, 1: 0}
    for k, c, ts, xs, ys, zs in T["agents"]:
        n = len(ts); tt, xx, yy, zz = [], [], [], []
        a = bx = by = bz = 0
        for i in range(n):
            a += ts[i]; bx += xs[i]; by += ys[i]; bz += zs[i]
            tt.append(a); xx.append(bx); yy.append(by); zz.append(bz)
        need = [vis(t / 10) for t in tt]
        for i in range(n - 1):                                     # a segment that overlaps a shown stretch keeps both ends
            lo, hi = tt[i] / 10, tt[i + 1] / 10
            if any(max(lo, a0) < min(hi, b0) for a0, b0 in V):
                need[i] = need[i + 1] = True
        idx = [i for i in range(n) if need[i]]
        if not idx:
            continue
        kc.append(str(k * 4 + c)); np_.append(len(idx)); kept[k] += 1; kept_pts += len(idx)
        p = None
        for i in idx:
            if p is None:
                tq.append(tt[i]); xq.append(xx[i]); yq.append(yy[i]); zq.append(zz[i])
            else:
                tq.append(tt[i] - tt[p]); xq.append(xx[i] - xx[p]); yq.append(yy[i] - yy[p]); zq.append(zz[i] - zz[p])
            p = i
    return {"kc": "".join(kc), "np": enc(np_, False), "t": enc(tq, False), "x": enc(xq, True), "y": enc(yq, True), "z": enc(zq, True)}, kept, kept_pts

GD = json.load(open(os.path.join(ROOT, "data", "live", "football_gameday.json"), encoding="utf-8"))
index = []

# the weekday morning the page already shows as a layer: the baseline the scenarios are measured against
TF = json.load(open(os.path.join(SITE, "data", "traffic.json"), encoding="utf-8"))
dm = TF["demand"]; st = TF["stats"]
index.append({
    "id": "weekday-morning", "number": 0, "baseline": True, "title": "An ordinary weekday morning",
    "summary": f"The twin's weekday-morning model, the yardstick for the scenarios: through traffic ({dm['through_cars_per_hour']:,} cars an hour), "
               f"{dm['commuter_cars']:,} commuters driving to campus in two waves, {dm['dorm_walkers']:,} residents walking to class and a class change "
               f"of about {dm['class_change_walkers']:,} people at 8:52. It is the Morning traffic layer, played as a scenario.",
    "watch_for": ["Commuters turning into the decks off Cameron Blvd, Mary Alexander Rd and University City Blvd",
                  "Residents walking from the halls to class in the two waves",
                  f"The counter above campus: at most {st['peak_cars_inside'][0]} cars and {st['peak_pedestrians_inside'][0]:,} people on campus at once"],
    "clock": {"start": "07:30", "end": "09:15", "speed": 10, "loop": True},
    "timeline": [{"at": "07:30", "say": "through traffic and the first commuters"},
                 {"at": hhmm(dm["commuter_waves"][0][0]), "say": "first wave: commuters drive in and park; residents walk to class"},
                 {"at": hhmm(dm["commuter_waves"][1][0]), "say": f"second wave of commuters, and the class change at {hhmm(dm['class_change_wave'][0]).lstrip('0')}"},
                 {"at": st["peak_cars_inside"][1], "say": f"the most cars on campus this morning: {st['peak_cars_inside'][0]}"}],
    "weather_states": None, "camera": {"from": [35.2985, -80.7300, 560.0], "to": [35.3060, -80.7330, 215.0]},
    "gameday": None, "flood": None,
    "assumptions": ["Demand from the twin's weekday model (docs/status/traffic.md), not counts: uncalibrated.",
                    "Same network, signals and parking weights as the three scenarios."],
    "sources": ["Weekday model: pipelines/traffic/campus_traffic.py, docs/status/traffic.md",
                "Road network, buildings and parking: OpenStreetMap (ODbL, (c) OpenStreetMap contributors); simulation: Eclipse SUMO"],
    "playback": {"legacy": "data/traffic.json", "bytes": os.path.getsize(os.path.join(SITE, "data", "traffic.json")),
                 "agents": st["agents"], "peak_cars_inside": st["peak_cars_inside"], "peak_pedestrians_inside": st["peak_pedestrians_inside"]},
})

for path in sorted(glob.glob(os.path.join(ROOT, "data", "scenarios", "*.json"))):
    S = json.load(open(path, encoding="utf-8"))
    if S.get("schema") != "charlotte-twin-scenario/1":
        continue
    lay = S.get("layers") or {}
    E = {k: S.get(k) for k in ("id", "number", "title", "summary", "watch_for", "clock", "timeline", "weather_states", "camera", "assumptions", "sources")}
    E["gameday"] = lay.get("gameday"); E["flood"] = lay.get("flood"); E["spans"] = shown(S)
    pb = (lay.get("traffic") or {}).get("playback")
    if pb:
        T = json.loads(gzip.open(os.path.join(ROOT, "data", pb)).read())
        packed, kept, kept_pts = pack(T, E["spans"])
        name = S["id"] + ".json"
        doc = {"v": 1, "id": S["id"], "w0": T["window_s"][0], "w1": T["window_s"][1], "origin": T["encoding"]["origin_lonlat"],
               "n": len(packed["kc"]), "points": kept_pts, **packed,
               "counts": {"t0": T["counts"]["minute_start_s"][0], "step": 60, "cars": T["counts"]["cars"], "peds": T["counts"]["pedestrians"]},
               "credit": T["source"] + "; uncalibrated"}
        with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
            json.dump(doc, f, separators=(",", ":"))
        size = os.path.getsize(os.path.join(OUT, name)); st = T["stats"]
        E["playback"] = {"url": "data/scenarios/" + name, "bytes": size, "agents": st["agents"], "kept": kept,
                         "peak_cars_inside": st["peak_cars_inside"], "peak_pedestrians_inside": st["peak_pedestrians_inside"]}
        cl = T.get("closures") or {}
        if "crossings" in cl:   # heavy rain: campus roads across the floodplain close while the creek is at moderate stage
            E["flood"] = dict(E["flood"] or {}, closed_from_s=cl["from_s"], closed_to_s=cl["to_s"], stage_ft=cl["stage_ft"],
                              crossings=sorted({c["road"] for c in cl["crossings"]}))
        if "kickoff_s" in T:
            E["gameday"] = dict(E["gameday"] or {}, kickoff_s=T["kickoff_s"], game_end_s=T["game_end_s"])
        print(f"{S['number']} {S['id']}: {T['stats']['agents']} -> kept {kept}, {sum(len(a[2]) for a in T['agents']):,} -> {kept_pts:,} points, {size / 1e6:.1f} MB")
    if E["gameday"]:
        notes = E["gameday"].get("entrance_notes") or {}
        E["gameday"]["entrances"] = [{"id": e["id"], "label": e["label"], "open": e["open"], "note": notes.get(e["id"]), "lon": e["lon"], "lat": e["lat"]} for e in GD["entrances"]]
        E["gameday"]["phillips_road"] = GD["phillips_road"]["coordinates"]
        E["gameday"]["stadium"] = {k: GD["stadium"][k] for k in ("name", "lon", "lat")}
        E["date"] = min(g["date"] for g in GD["home_games"])        # a home Saturday in the twin's game-day data, for the light
        assert datetime.date.fromisoformat(E["date"]).weekday() == 5
        E["date_note"] = f"Shown on {datetime.date.fromisoformat(E['date']).strftime('%A %d %B %Y').replace(' 0', ' ')}, the first home Saturday in the twin's game-day data, for the September light; the game, the crowd and the kickoff time are assumptions."
    if E["flood"] and E["flood"].get("storm"):
        E["date"] = E["flood"]["storm"].split("_")[-1].split(".")[0]   # the storm's day, so the sun and the leaves match it
        E["date_note"] = f"Shown on {datetime.date.fromisoformat(E['date']).strftime('%d %B %Y').lstrip('0')}, the day of the storm; its gauge record is played {abs(E['flood']['shift_h'])} hours earlier."
    index.append(E)

rush = next((e for e in index if e["id"] == "rush-overload"), None)
if rush:
    index[0]["camera"] = rush["camera"]   # the baseline seen from where its stress test is, to compare the two
index.sort(key=lambda e: (e["number"] == 0, e["number"]))
json.dump({"v": 1, "note": "Simulated what-ifs from the Charlotte twin (SUMO, uncalibrated): how such a day would play out, not a forecast.",
           "scenarios": index}, open(os.path.join(OUT, "index.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("wrote", os.path.join(OUT, "index.json"), os.path.getsize(os.path.join(OUT, "index.json")), "bytes")
