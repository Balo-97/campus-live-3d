# Data sources and their terms

The MIT licence in [LICENSE](LICENSE) covers the code only. Each dataset in `data/` and the snapshot files keeps the terms of its source, below. The page shows the main credits on screen, and its About panel lists the sources.

| Data | Where it is | Source | Terms and credit |
|---|---|---|---|
| Terrain (5 m grid), building outlines from the LiDAR (727), building heights and roof steps, bridge decks, tree tops (21,331), water bodies, the ground image, shade on walkways | `data/twin.json`, `data/trees.json`, `data/shade.json`, `data/basemap_1m.jpg`, `data/basemap_2m.jpg` | Mecklenburg County GIS, LiDAR 2025 (flown 21 January 2025), from the county's Aerial & LiDAR Downloader | The downloader's tiles are offered for personal use, and the county's data disclaimer says it does not support secondary distribution of its data. This repository holds derived layers only, no point clouds or tiles, credited to Mecklenburg County GIS. Check with the county before reusing them. |
| Floodplains: FEMA (existing) and Community (future), 1 % annual chance | `data/twin.json` | Mecklenburg County GIS | CC BY-NC-SA 4.0: credit Mecklenburg County, non-commercial use, share adaptations alike. |
| Building footprints and names (108), streets and street names, the path, sidewalk, crossing and stairs network, creek lines, Blue Line track paths, parking deck footprints, sirens and shelters, game-day entrance and Phillips Road positions | `data/twin.json`, `data/streets.json`, `data/routes.json`, `data/trains.json`, `data/scenarios/index.json` | OpenStreetMap | © OpenStreetMap contributors, Open Database License (ODbL) 1.0. The databases in `data/` that derive from OpenStreetMap are available under the ODbL. |
| Simulated traffic: the weekday morning and the three scenarios | `data/traffic.json`, `data/scenarios/*.json` | The Charlotte twin's SUMO runs (Eclipse SUMO) on the OpenStreetMap network, with heights from USGS 3DEP | Simulation output on OpenStreetMap data (ODbL, as above). The demand is the project's own assumption and uncalibrated. |
| Blue Line stations and weekday timetable | `data/trains.json` | Charlotte Area Transit System (CATS) GTFS, feed valid 25 November 2026 to 31 January 2027; rail heights from USGS 3DEP | Credit: CATS. |
| Mallard Creek gauge readings and the storm record of 12 November 2020 | `data/twin.json`, `readings.json` | USGS site 0212414900 (approved data); flood categories and impacts from the National Weather Service (MCLN7) | US Government works, public domain. |
| Toby Creek campus gauge and its reference levels | `data/twin.json`, `readings.json` | FINS Live site 953, Charlotte-Mecklenburg Storm Water Services | Credit: Charlotte-Mecklenburg Storm Water Services. |
| Weather snapshot | `readings.json` | National Weather Service (KJQF, KCLT) | Public domain. |
| Niner Transit routes and a 15-minute recording of the live bus feed (9 December 2026) | `data/buses.json`, `bus_recording_2026-12-09.json` | UNC Charlotte Niner Transit (Passio GTFS-Realtime) | Credit: UNC Charlotte. |
| Parking deck availability snapshot | `readings.json`, `data/twin.json` | UNC Charlotte parking availability | Credit: UNC Charlotte. |
| Emergency phones, the police station, evacuation areas, AED locations, building evacuation plans | `data/twin.json` | UNC Charlotte campus map layers and Environmental Health and Safety | Credit: UNC Charlotte. |
| Game-day rules and entrances | `data/scenarios/index.json` | UNC Charlotte Parking and Transportation Services; positions from OpenStreetMap | Credit: UNC Charlotte; ODbL for the positions. |
| Building energy use intensity, 2024 and 2025 | `data/twin.json` | City of Charlotte, Power Down the Crown | Credit: City of Charlotte. |

Loaded at run time, not stored here: three.js r160 (MIT) from jsDelivr, and the Barlow Semi Condensed and Public Sans fonts (SIL Open Font License) from Google Fonts. The text of the campus tour was written for this project; each stop links the pages its facts were checked against.
