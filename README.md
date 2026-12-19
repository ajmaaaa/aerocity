<div align="center">
  <img src="docs/aerocity.png" width="104" height="104" alt="AeroCity icon" />
  <h1>AeroCity</h1>
  <p>Find the shortest route across a coastal city, then take the drive.</p>
  <p><a href="#run-aerocity">Run AeroCity</a> &nbsp; / &nbsp; <a href="#your-first-trip">Your first trip</a> &nbsp; / &nbsp; <a href="#controls">Controls</a> &nbsp; / &nbsp; <a href="#how-the-route-works">How the route works</a></p>
  <img src="docs/aerocity-archipelago.png" width="100%" alt="Four islands connected by bridges, with the airport, city center and harbor on the main island" />
</div>

AeroCity generates an isometric city with its own coastline, street grid and neighboring islands. Pick a start and destination on the map. Watch A* search from both ends, then follow the car as it queues at traffic lights, takes one-way streets and crosses bridges.

## Run AeroCity

Install [Python 3.10 or newer](https://www.python.org/downloads/) and [Git](https://git-scm.com/downloads), then clone the repository:

```sh
git clone https://github.com/ajmaaaa/aerocity.git
cd aerocity
```

**Windows (PowerShell)**

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

**Linux or macOS**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
```

The game uses Pygame Community Edition. The city artwork ships in `assets/city.pak`, so you can play without building the assets first.

## Your first trip

The controls are in Indonesian. For a quick tour, open **Lainnya** and choose **Demo rute A\***. To plan your own drive:

1. Choose **Mulai** on the title screen.
2. Select **Asal** and click a street near the harbor. Select **Tujuan** and click a street on another island. **Acak** picks both intersections for you.
3. Press **Space** to start. Pause with **Space** again, then drag the timeline to inspect the search or replay a turn.
4. Press **R** to clear the trip or **N** to generate a different city.

## Explore the waterfront

<p align="center">
  <img src="docs/day.webp" width="49%" alt="Daylight on the elevated railway, waterfront park and container terminal" />
  <img src="docs/night.webp" width="49%" alt="The same streets after dark, with lights in the towers and along the railway" />
</p>

Press **P** to visit the port, **T** to follow the railway to the central station or **V** to watch aircraft taxi, take off and land. Press **W** to find the whale offshore.

A day lasts four minutes on the automatic clock. Seasons change independently. Try **F** to visit the market square, then **8** to see the winter tree and watch snow settle on the roofs. Press **4** to return to the seasonal cycle.

## Controls

| Action | Mouse or keyboard |
| --- | --- |
| Set origin or destination | **A** or **B**, then click a road |
| Play, pause or step through a route | **Space** or **Enter** to toggle playback, **Left** or **Right** to step |
| Zoom and pan | Scroll at the cursor and drag the map. Dragging stops the follow camera. |
| Fit the map or cycle through islands | **C** or **U** |
| Open the minimap | **M**, then click or drag on the minimap |
| Visit downtown, the clock tower or the square | **D**, **J** or **F** |
| Visit the mosque, school or park | **I**, **S** or **Y** |
| Set the clock | **0** automatic, **1** day, **2** sunset, **3** night |
| Set the season | **4** automatic, **5** spring, **6** summer, **7** rain, **8** winter |
| Choose light, dark or automatic controls | **K** |
| Toggle the road graph, city motion or controls | **G**, **L** or **H** |
| Toggle full screen | **F11** |
| Close the current tool or return to the title | **Esc** |

## How the route works

The road network is a directed graph. The forward search follows outgoing streets from the origin. The reverse search follows incoming streets from the destination, so the two searches can meet without sending the car against one-way traffic.

The cost of each road is its length along the curve in ground coordinates. Measuring the line on screen would make some directions look shorter because of the isometric view. A* minimizes **distance**, not travel time. A queue at a red light can delay the car without changing the chosen route.

During playback, **Simpul** counts route nodes reached and **Ruas** counts completed road segments. **Dikunjungi** counts nodes evaluated by either search. **Jarak** shows the route length in kilometers. **Pencarian** measures the search in milliseconds, not the drive.

## Development

Use the virtual environment’s Python for these commands. To run the tests:

```sh
python -m pip install pytest
python -m pytest tests/
```

If you edit the artwork in `assets/components/`, run `python -m assets.bake_city` to rebuild the texture pack. To adjust the starting window size or frame rate, edit `SCREEN_W`, `SCREEN_H` or `FPS` in `config.py`.

## License

Developed for educational and academic purposes. All rights reserved by the authors.
