# Campus Live 3D: the web version of the UNC Charlotte twin (9 Dec 2026)

*These notes come from the full Charlotte Twin project, where this page lives in `web/campus_live_3d/` (the root of this repository) and its pipeline in `pipelines/web/`. Other paths, such as `data/live/` or `pipelines/traffic/`, are in that project and not in this repository.*

**Campus Live 3D: UNC Charlotte Campus Twin** is a browser version of the UNCC pilot: one HTML page with three.js, published
as a Claude artifact (https://claude.ai/artifact/PsyfwcvbqyJLd4wkZ3X9At, private until shared). The page is in
`web/campus_live_3d/`; the pipeline that builds its data is in `pipelines/web/`.

## Why it does not use the Google tiles

A published artifact runs under a content security policy: it loads its own files and libraries from a few CDNs, and
nothing else (no Cesium ion, no Google tiles, no live feeds, no remote images). So the web twin is built from public
survey data instead, in the same local frame as the twin's other layers, and it reuses the twin's own data files.

## What is in it

| Layer | Source | Notes |
|---|---|---|
| Model extent | LiDAR 2025, the 11 tiles over campus | 6.36 km², the 12th (south-east, off campus) tile is not in the set, so the model is an L-shaped block |
| Terrain | LiDAR 2025 ground returns (class 2), 1 m mean, gaps filled | 5 m grid, 615 x 475 nodes, 177.9 to 229.8 m NAVD88 |
| Ground image | LiDAR classes (ground, road surface 11, vegetation, buildings), return intensity, no returns over water, light hillshade | `basemap_1m.jpg` (3,070 x 2,370 px) and `basemap_2m.jpg` for phones |
| Buildings | 108 named OSM footprints (`data/live/uncc_buildings.geojson`) + 727 outlined from the LiDAR building class (6) | LoD1.5: each building is split into height parts (3 m bands of the median-filtered roof, merged below 40 m² or 3 %), 1,536 parts. Roofs from the LiDAR, so buildings finished after 21 Jan 2025 are missing or, for OSM ones, estimated (only *Truist*). Info panels: OSM tags, floodplain flags, Power Down the Crown energy (17), emergency (AEDs in 78, assembly, refuge, plan PDFs, phones inside) |
| Bridges | LiDAR bridge decks (class 17) | 8 decks, 1.35 m thick slabs |
| Trees | `data/live/uncc_trees.json` (9,673 campus tree tops) + 11,658 found off campus the same way | 21,331 in all; crown colour follows `leaf_on` from the shade file |
| Creeks, lakes | `data/water/creeks.geojson` (Toby and Barton Creeks), water bodies from the LiDAR (no returns), named from `lakes.geojson` | 19 water bodies; Davis Pond, Hechenbleikner Lake, University Lake named |
| Floodplains | `data/water/floodplains_uncc.geojson` | painted on the ground, coloured by the Mallard Creek flood category, as `flood.py` does |
| Gauges | `data/water/flood_gauges.json`, the storm of 12 Nov 2020 | Toby Creek (FINS 953) as a glass staff with its six reference rings (3x height); Mallard Creek (USGS 0212414900) is 2.0 km past the model's north-east edge, so it is a pin on the edge. What-if slider and a 40-second replay of the record flood; at moderate stage the scenario's closed roads (Phillips Rd, Cameron Blvd x2, Championship Ln, from `closures.add.xml`) show with barriers |
| Blue Line | `data/transit/blue_line_motion.json`, `blue_line_heights.json` | both tracks over the model (chainage 27,540 to 30,025 m and 0 to 2,435 m), viaduct piers, platforms at JW Clay Blvd and UNC Charlotte-Main; 12 two-car trains placed with the same accelerate / cruise / brake legs, stops and layovers as `trains.py` (28 m cars) |
| Parking | `data/live/uncc_parking_decks.geojson` | roofs coloured by the free share in the snapshot |
| Shade | `data/live/uncc_shade.json` | 8,488 pieces on 1,877 walkways, coloured for the clock's month and hour (21st of the month), with the length-weighted share in shade |
| Traffic | `data/traffic/uncc_campus_weekday_am.json` | 5,560 cars and 8,207 walkers, 7:30 to 9:15, loaded only when the layer is turned on (13.8 MB) |
| Emergency | `data/live/uncc_emergency.geojson` | 208 outdoor phones (Code Blue blue, Yellow Box yellow), AED markers on roofs, 5 evacuation areas, police, 3 sirens, 3 small shelters |

Tools: search (buildings, stations, gauges, evacuation areas), saved views (incl. the district file's *Above the Smith
Building*), a measure tool (ground and straight distance, height difference, bearing, slope), building colour by use,
energy or floodplain, and a clock (live Charlotte time, or a set time at 1x to 600x) that drives the sun, shadows, night
windows, trains and shade.

## Live on the PC, a snapshot when published (9 Dec, evening)

The page tries the public feeds itself. Run from the PC with `web/campus_live_3d/start-server.bat` (or from any ordinary
web host) the browser may read them, and the page goes live; inside the published artifact the sandbox blocks them and the
page keeps its snapshot. All four feeds allow cross-origin reads (checked 9 Dec): Niner Transit (Passio), USGS NWIS,
the FINS Live gateway and NWS.

- **Buses:** Niner Transit's GTFS Realtime positions every 10 s, drawn 12 s behind the feed and gliding between fixes,
  in route colours with labels and a card (speed, seats), as `buses.py` does. Niner Transit publishes no timetable, so
  without the feed the page plays `data/buses.json`: 15 minutes of the live feed recorded on 9 Dec, 7:37 to 7:52 pm
  (9 buses: Silver x4, Green x3, Gold x2; one fix about every 20 s), in a loop. The raw recording is
  `web/campus_live_3d/bus_recording_2026-12-09.json`.
- **Gauges and weather:** Mallard Creek (USGS) and Toby Creek (FINS) every 5 minutes, NWS KJQF; the gauge cards say
  *live*. The flood colours and the edge pin follow the live stage.
- **Trains:** labels follow every train on the model (*Blue Line → UNC Charlotte–Main*, *at JW Clay Blvd*, *leaves
  7:52 pm*), two trains waiting at the terminus stand on its two tracks, the status line gives trains running, trains
  waiting and the next arrival at UNC Charlotte–Main, and *Follow a train* (or *Follow this train / bus* on a card) keeps
  the camera on it until you drag the view.

Deploying to GitHub Pages later (the plan for an example project) needs no code change: relative paths, live feeds.
Before a public repo: the county LiDAR terms (derived heights, outlines, tree tops and the ground image), OSM's ODbL
(attribution, share-alike for the derived buildings, paths and water), CC BY-NC-SA for the floodplains.

## Snapshot readings

The page cannot fetch live feeds, so it shows the latest values read when it was built, with their times, and links to
the live pages. They are in `web/campus_live_3d/readings.json` (read in the desktop app's browser on 9 Dec 2026):

- Mallard Creek: 2.76 ft, 11.6 ft³/s at 19:05, normal (24 h of 20-minute values for the sparkline)
- Toby Creek: 0.53 ft at 19:06, steady; 24 h high 0.58 ft; FINS forecast peak 0.72 ft at 06:00 on 10 Dec
- Parking (19:17): Cone Deck visitor 48 %, East Deck 2/3 90 %, Central Deck 0 %, the rest 100 % free
- NWS: 11 °C at KJQF (17:50), cloudy (KCLT)

To refresh: edit `readings.json`, run `python3 pipelines/web/build_web.py`, and republish the changed files.

## Rebuild

Needs Python with numpy, scipy, Pillow, laspy[lazrs], pyproj, shapely and rasterio, the LiDAR tiles in
`data/raw/lidar_2025/` and the SUMO network (`data/traffic/sumo/uncc_campus/uncc_campus.net.xml`, for the closures).
Intermediate rasters go to `data/raw/lidar_2025/derived/web/` (git-ignored).

```
python3 pipelines/web/lidar_raster.py         # 1 m grids from the 11 LAZ tiles (about 1 minute)
python3 pipelines/web/lidar_products.py       # coverage, filled ground, water, the ground image
python3 pipelines/web/lidar_buildings.py      # LoD1.5 buildings
python3 pipelines/web/lidar_trees_terrain.py  # off-campus tree tops, 5 m terrain
python3 pipelines/web/build_web.py            # web/campus_live_3d/data/*.json
python3 pipelines/web/build_streets.py        # web/campus_live_3d/data/streets.json from data/raw/osm_traffic/uncc_network.osm.xml
python3 pipelines/web/build_routes.py         # web/campus_live_3d/data/routes.json, the network for Directions (same OSM file)
python3 pipelines/web/build_scenarios.py      # web/campus_live_3d/data/scenarios/ from data/scenarios/ and their SUMO playbacks
cd web/campus_live_3d && python3 -m http.server 8000   # preview at http://localhost:8000
```

The local frame matches the rest of the twin: x east and y north in metres from 35.30639, -80.73333, x = (lon - lon0) x
m/deg lon, y = (lat - lat0) x m/deg lat. State Plane to local is an affine fit over the tiles (max error 0.21 m).

## Interface (9 Dec, night)

- A rail of buttons on the left opens and closes Layers, Views, Water and Details; Measure, Follow a train, About and
  Hide sit below them. Every panel also closes with its X. On a phone the panels are tabs and open one at a time as
  bottom sheets.
- The status line at the top folds to a small Status pill, and the clock bar folds to the time alone. H hides
  everything; the Show the interface button or Esc brings it back.
- The page remembers which panels were open (browser storage, key campus-live-3d.ui.v1).
- The 3D view is shifted so that what the camera turns around stays in the middle of the free part of the screen; on a
  phone a tap also slides the model so the tapped building sits above the sheet.
- Keys: L layers, V views, W water, D details, M measure, F follow a train, H hide, / search, Esc (listed in About).
- Zoom buttons (+ and −) at the bottom right of the model, beside the right-hand panels when they are open (top right
  under the title on a phone); the + and − keys do the same. Each press moves the camera 1.8 times closer or further.
- Gauge cards: shorter times (the time alone for today, the age once a reading is over 1.5 hours old), live or snapshot
  in the corner, the site numbers on the links.

## Streets (9 Dec, night)

- Source: `data/raw/osm_traffic/uncc_network.osm.xml`, the project's Overpass extract of every highway way
  (29 Nov 2026, ODbL). Motorways to residential streets, service roads (not parking aisles or driveways) and busways;
  no footways, paths or tunnels. Clipped to the model: 659 pieces, 77 km of road, 103 named streets.
- Width from the mapped lanes (3.4 m each), else by class. Drawn as a dark casing under a pale fill (gold for major
  roads), draped on the 5 m terrain; pieces tagged as bridges sit on the LiDAR deck. They fade in between 2.35 and 1.5 km
  from the point the camera looks at (the overview is 2.6 km), and glow faintly at night.
- Names follow the street and show once the straight stretch they sit on is longer on screen than the name
  (abbreviated: Blvd, Rd, Dr, N, E...). 167 anchors, at the straightest stretch of every ~320 m of each street.
- Hover a street for its name; click it (or search for it) for its class, speed limit and lanes as mapped, direction
  and length in the model, with a link to the piece on OpenStreetMap. The selected street is outlined in gold.
- Streets is a layer (on by default); the Names layer also hides street names.

## Campus tour (9 Dec, night)

- Twelve stops, about four minutes: welcome, Atkins Library, Popp Martin Student Union, North Village (buildings coloured
  by energy change), UNC Charlotte-Main Station (next departure), Jerry Richardson Stadium (flood what-if at 19.5 ft with
  the closed roads), the research campus (EPIC), Toby Creek (gauge readings and floodplains), Halton Arena,
  Hechenbleikner Lake, the Botanical Gardens, and an overview to finish.
- Each stop flies the camera there, turns slowly around it, outlines the building, sets the layers it needs and shows a
  line of the twin's own data. The layers, colours, flood what-if, panels and clock go back to how they were when the
  tour ends. In the dark the tour runs at 11 am and the clock returns to live afterwards.
- Start it from the tour button on the left bar, from Views, or with T. Arrows step, space pauses, Esc ends it;
  dragging the model pauses it and Resume flies back. On a phone the tour is a bottom sheet.
- The text of every stop was checked against the sources linked on it (December 2026): UNC Charlotte pages (library,
  Student Union, housing, gardens, Inside UNC Charlotte), Clio, Axios and University City Partners. Edit the stops in
  `TOUR` in `index.html`.
- OpenStreetMap spells Holshouser Hall "Holhouser Hall"; `build_web.py` corrects the name (worth fixing in OSM too).

## Directions (9 Dec, late)

- The Directions panel (left bar, R, or the Route tab on a phone) plans a route between two buildings, stations or
  campus places, typed with suggestions, or markers dropped on the model with the pin buttons. The building and station
  cards have Route from here and Route to here.
- Three modes: Walk, Step-free (no stairs, no paths mapped as not wheelchair-accessible, steep slopes penalised) and
  Drive (one-way streets respected, speed limits or class defaults). A* over the network in the browser.
- Network: `data/routes.json` from the project's OSM extract, clipped to the model: 7,397 junctions, 9,613 edges,
  3,335 sidewalk pieces (1,254 named after the street they follow) and 1,105 crossing pieces (594 named after the
  street they cross), 184 stairs. Parking aisles are included; indoor corridors are not.
- A building joins the network on the side that faces the other end of the route.
- Heights: the LiDAR terrain, with bridges on the LiDAR decks and tunnels on a straight line. Shown: climb, descent,
  height change, steepest slope over 15 to 20 m (stairs counted apart), start and end heights, a height profile that
  moves a marker along the route on the model, and the route coloured by slope (stairs purple).
- Times: walking by Tobler's hiking function (about 5 km/h on the flat), stairs and walking along main roads
  slowed; driving from the speed limits, with no traffic or signals.
- Turn-by-turn steps name streets, sidewalks and crossings; clicking a step flies there.

## Simulations (10 Dec)

- The Simulations panel (left bar, S, or the Sims tab on a phone) plays the twin's what-if scenarios from
  `data/scenarios/` with their own day, hours, SUMO traffic, timeline captions, weather and closures: 1 Game-day
  gridlock, 2 Heavy rain and flooding, 3 Rush-hour overload, and the ordinary weekday morning they are measured against
  (the Morning traffic layer, played as a scenario). One more plays the shade on the walkways through a day of a chosen
  month. Stop, or Live on the clock bar, puts the layers, the flood what-if and the clock back.
- Days: game day on Saturday 11 Sep 2027 (the first 2027 home Saturday in `data/live/football_gameday.json`, for the
  September light; the game, the crowd and the kickoff stay assumptions), the flood on 12 Nov 2020 (the storm's day; its
  gauge record 3 hours earlier, as the scenario says), the weekday mornings today or on the next weekday, the shade on
  the 21st of the month.
- The player: the time, the timeline's caption, a scrubber marked with the timeline's moments, play, restart, stop, and
  the scenario's speed or 3 or 10 times it; the game is skipped (19:10 to 22:15) as the file says. Two small charts give
  the cars and the people on foot inside the campus geofence minute by minute, each on its own scale (the gold line is
  the clock; hover for values, click or drag to jump). Watch for, the closures, the summary, the assumptions and the
  sources come from the scenario file.
- Heavy rain: an overcast sky, haze from the visibility, rain on the screen and darker wet ground, from the file's
  weather states; the Mallard Creek what-if follows the 2020 gauge record minute by minute, the floodplains take its
  category, and the roads across Toby Creek close from 8:20 to 11:05 as in the playback.
- Game day: the four entrances closed to cars, the two open only to CRI permit holders and the two that stay open are
  labelled on the model (barriers at the closed ones), and Phillips Road is drawn closed (`football_gameday.json`).
- While a simulation plays, the live buses and the Morning traffic layer step aside. On a phone a strip under the
  title shows what is playing, with Stop, while the panel is closed.
- People on foot are drawn wider than tall when the camera is far, so a crowd reads as dots rather than columns (the
  Morning traffic layer too).
- Data: `pipelines/web/build_scenarios.py` keeps from each playback (`data/traffic/scenarios/*.json.gz`) only what the
  scenario's clock shows, every point unchanged (deciseconds, microdegrees, decimetres), and writes the numbers as
  variable-length integers in base64url text that the page decodes into typed arrays: game day 47,798 of 53,841 agents
  and 3.61 of 4.21 million points (22.9 MB), heavy rain 22,807 agents and 1.47 million points (9.5 MB), rush overload
  21,091 agents and 1.32 million points (8.4 MB). Decoded back, every point is one of the source's. A server that
  compresses JSON sends about 24 MB for the three.
- After adding or changing a scenario (and running `campus_scenarios.py` for it), run `build_scenarios.py` too, so the
  web panel lists it.

## Checks (9 Dec)

- Headless Chromium (software WebGL) at 1440 x 900, 1280 x 720 and 400 x 860: no script errors; day, dusk and night
  lighting; trains at UNC Charlotte-Main; traffic, shade and the flood what-if at 20 ft (moderate, closures shown).
- Building outlines drawn over the LiDAR ground image: the OSM footprints sit on the LiDAR roofs.
- Interface (9 Dec, night): every panel closed and reopened, hide mode, the keys, the folded clock and status line,
  and a phone tap that opens the details sheet, with real clicks and taps in headless Chromium.
- Directions (9 Dec, late): walk, step-free and drive between typed places, a building clicked with the pin and a
  marker dropped on open ground; the height profile hover; the phone layout. No script errors.
- Simulations (10 Dec): every simulation played in headless Chromium at 1440 x 900 and on a 390 x 844 phone: rush
  overload at its 8:59 peak (1,025 cars and 8,089 people on foot drawn), heavy rain at the 9:35 crest (rain, 19.99 ft,
  moderate, roads closed), game day across the skipped game (19:09 to 22:15) and at the 10:50 pm peak (12,585 people on
  foot), the weekday morning, the shade day in December and June. Live, Stop, the status line's Stop and the tour put
  everything back; the Morning traffic layer still works. The packed files rebuilt on the PC match the published ones
  byte for byte. No script errors.
- Not yet seen in the claude.ai viewer itself (the built-in browser is not signed in to Claude).

## Licences and cautions

- Mecklenburg County's downloader tiles are for personal use; the page carries only derived layers (heights, outlines,
  tree tops, the ground image) and credits Mecklenburg County GIS. Check the county's terms before sharing it publicly.
- Floodplains: CC BY-NC-SA 4.0 (non-commercial, credit). OSM data: ODbL, credited on screen. USGS: public domain.
- No water or sewer network geometry is in the page.
