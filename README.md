# Campus Live 3D: A Digital Twin Concept for UNCC

An explorable 3D digital twin of the UNC Charlotte campus that runs in the browser. It is one HTML page (three.js) and its data, built from Mecklenburg County LiDAR, OpenStreetMap and public sensor feeds, with what-if simulations of a game day, a flood and a rush hour.

**[Open the live demo](https://balo-97.github.io/campus-live-3d/)**. A desktop browser works best. The first load is about 5 MB; the traffic and the simulations load when you start them (8 to 23 MB each).

![Rush-hour overload at the 8:59 class change: thousands of people on foot between the buildings, the counts on campus charted minute by minute](docs/img/rush-hour.jpg)

Campus Live 3D is the web companion of a larger Charlotte digital twin built in Unreal Engine 5.6 with Cesium. That version streams Google's photorealistic 3D tiles, which a static web page cannot use, so this one rebuilds the campus from public survey data in the twin's own local frame and reuses the twin's layers: gauges, trains, shade, traffic, emergency information and floodplains.

It is an independent concept, not an official product of UNC Charlotte, Mecklenburg County, the City of Charlotte or CATS.

## The paper

[**Defining a Smart City**](docs/Defining%20a%20Smart%20City.pdf) (PDF, 19 pages, November 2026) is the research behind this concept. It reviews smart city definitions published from 2020 to 2026 and proposes this one:

> A smart city has three parts, linked by digital data: (1) physical and digital infrastructure that senses conditions and delivers services; (2) a community that uses and shapes that infrastructure and keeps decision-making human-centered, with AI in support; and (3) outcomes that show quality of life is both good and improving, fairly and durably, in everyday conditions and in crises.

The paper maps the definition onto the six pillars (Economy, Mobility, Governance, Environment, People and Living), tests Charlotte against it, and looks at how smart cities reduce the risk of natural and human-made disasters. Campus Live 3D is a small working example of its digital link on one campus: live creek gauges, buses and weather, and simulations of a flood, a game day and a rush hour to rehearse a crisis before it comes.

## What you can do

- **Explore the campus:** 835 buildings with their roof steps (108 named from OpenStreetMap, the rest outlined from the LiDAR), 21,331 trees, the terrain, bridge decks, creeks and lakes, and streets whose names appear as you zoom in. Click a building, street, station, gauge, train, bus or tree for its details: use, floodplain, energy and emergency information for buildings, speed limits and lanes for streets, next departures for stations.
- **Run the clock:** live Charlotte time, or any day and time at up to 600 times real speed. The sun, the shadows, lit windows at night, the LYNX Blue Line trains on their timetable and the shade on the walkways all follow it.
- **Watch the water:** the Toby Creek gauge on campus (FINS 953) and the Mallard Creek gauge (USGS 0212414900), the floodplains coloured by the flood category, a what-if slider for the creek level, and a replay of the record crest of 12 November 2020.
- **Play simulations:** the twin's three what-if scenarios, each with its own day, simulated traffic, timeline, weather and closures, beside the ordinary weekday morning they are measured against. Charts give the cars and the people on foot on campus minute by minute; click them to jump in time.
  1. **Game-day gridlock:** a sold-out Saturday night game. About 18,000 fans arrive while six of the eight campus entrances are closed to cars, then everyone leaves at once.
  2. **Heavy rain and flooding:** the 2020 storm's gauge record replayed three hours earlier, into the morning commute, under heavy rain; the campus roads across Toby Creek close at moderate flood stage.
  3. **Rush-hour overload:** twice the commuters and about 2.3 times the walkers of the weekday model, all peaking at the 8:52 class change.

  One more plays the shade on the walkways through a day of any month.
- **Get directions:** a walk, a step-free walk or a drive between buildings, places or markers you drop, with the climb along the way, a height profile and turn-by-turn steps.
- **Take the tour:** twelve stops in about four minutes, from Atkins Library to the Botanical Gardens.
- **And more:** layers for parking decks, emergency phones, AEDs and evacuation areas, building energy and morning traffic; saved views, search, a measure tool and a phone layout.

| Heavy rain and flooding at the crest | Game day, after the final whistle |
|---|---|
| ![The floodplains of Toby Creek in red at moderate flood stage, rain on the screen, Cameron Boulevard closed](docs/img/flood.jpg) | ![Fans walking out of Richardson Stadium at night, Phillips Road closed](docs/img/game-day.jpg) |

## Live, snapshot or simulated

- **Live** when the page is served from a web host (GitHub Pages, any static server, or `start-server.bat` on a PC): Niner Transit buses every 10 seconds, the two creek gauges and the National Weather Service every 5 minutes. When a feed cannot be read, the page falls back to a snapshot taken on 9 December 2026 (`readings.json`) and a 15-minute recording of the bus feed.
- **From timetables:** the Blue Line trains, from the CATS weekday schedule.
- **Simulated:** all traffic, with SUMO on the OpenStreetMap road and path network. The demand is uncalibrated: it shows how such a day would play out, not a forecast.

## Run it on your computer

The page needs to be served over `http://` (it does not work from `file://`). Any static web server will do.

- **Windows:** double-click `start-server.bat`. It finds Python, or falls back to `serve.ps1`, and opens http://127.0.0.1:8000.
- **Elsewhere:** run `python3 -m http.server 8000` in this folder, then open http://localhost:8000.

## What is in this repository

| Path | What it is |
|---|---|
| `index.html` | The whole app: markup, styles and script in one file. three.js r160 comes from jsDelivr and the fonts from Google Fonts. |
| `lib/map-controls.js` | three.js OrbitControls and MapControls, rewrapped for the global `THREE` |
| `data/` | Everything the page loads, in the twin's local frame: x east and y north in metres from 35.30639, -80.73333 |
| `data/scenarios/` | The simulations: their list (`index.json`) and their traffic, packed for the browser |
| `readings.json`, `bus_recording_2026-12-09.json` | The snapshot readings and the bus recording the data was built from |
| `pipelines/web/` | The Python scripts that built `data/` |
| `docs/build-notes.md` | How it was built: sources, numbers, checks and cautions |
| `docs/Defining a Smart City.pdf` | The paper |
| `start-server.bat`, `serve.ps1` | A local web server for Windows |

The scripts in `pipelines/web/` ran inside the full Charlotte Twin project. They read inputs that are not in this repository, such as the county's LiDAR tiles, the project's OpenStreetMap extract and the twin's SUMO runs, so they show how the data was made rather than run on their own here.

## Licences

- **Code** (`index.html`, `lib/`, `pipelines/`, the server scripts): MIT, see [LICENSE](LICENSE). `lib/map-controls.js` is adapted from three.js, also MIT ([lib/LICENSE-three.txt](lib/LICENSE-three.txt)).
- **Paper** (`docs/Defining a Smart City.pdf`): the author's own work, not covered by the code's MIT licence.
- **Data:** each dataset keeps its source's terms, listed in [DATA_LICENSES.md](DATA_LICENSES.md). In short:
  - Data derived from OpenStreetMap is under the ODbL, © OpenStreetMap contributors.
  - The floodplains are Mecklenburg County's, CC BY-NC-SA 4.0.
  - The terrain, building heights, trees, shade and ground image are derived from Mecklenburg County's LiDAR 2025 tiles, which the county offers for personal use; check with the county before reusing them.
  - USGS and NWS data are in the public domain.
