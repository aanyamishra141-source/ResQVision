# ResQVision

**Intelligent Disaster Response and Multi-Team Rescue Coordination**  
An educational disaster-response simulation built with Flask, Mesa, terrain-weighted A* pathfinding and Three.js.

> This is a synthetic academic simulation. It is not certified for real emergency response, does not ingest live GIS/sensor feeds and must not be used to direct real rescue operations.

## What the prototype demonstrates

- A procedurally generated 3D terrain with roads, buildings, vegetation, rubble, rescue zones and multiple perimeter entry points.
- Lightweight animated civilian figures that walk around the environment and become hidden/trapped markers when a disaster event is triggered near them.
- Building-collapse, landslide and rockfall event effects. Events add blocked terrain cells and can trigger A* route replanning.
- Six Mesa rescue squad agents and three ambulance agents, with continuous tick-based movement, search, extraction and return-to-base cycles.
- Terrain-weighted eight-direction A* with octile heuristic, blocked-cell avoidance and diagonal corner protection.
- Separate visual route channels: cyan for rescue squads and amber for ambulance extraction routes.
- Plus/minus zoom buttons, mouse-wheel zoom, orbit controls and camera reset.
- Mission overview, scenario/event setup, rescue-zone assessment, resource status, mission reporting and system architecture pages.

## Priority and dispatch policy

Each rescue zone receives a transparent educational priority score. The model normalises each factor to 0–100 and calculates:

`P = 0.35U + 0.25N + 0.20H + 0.10W + 0.10O`

- `U` — medical urgency of survivors (35%)
- `N` — number of survivors awaiting rescue (25%)
- `H` — environmental hazard exposure (20%)
- `W` — waiting time (10%)
- `O` — rescue opportunity (10%)

Accessibility is calculated separately using the A* route cost. Operators dispatch each available squad manually to a selected unassigned zone. Multiple squads can operate concurrently at different zones. Squad availability returns only after the squad completes its extraction-and-return cycle.

These weights and rules are a configurable project policy for demonstration, not a certified clinical triage protocol or a substitute for emergency-services procedures.

## Pages

- `/` — Mission Home
- `/dashboard` — Operational overview
- `/mission-setup` — Select a zone and trigger a simulated disaster event
- `/command-centre` — Main 3D simulation and dispatch controls
- `/zones` — Rescue-zone status and priority scores
- `/squads` — Rescue squad and ambulance status
- `/pathfinding` — A* method and terrain cost explanation
- `/mission-report` — Simulation timeline and run metrics
- `/architecture` — Components, priority policy and future scope

## Run on Windows

### Recommended

1. Install Python 3.10 or newer and enable **Add Python to PATH** during installation.
2. Extract the ZIP completely.
3. Open the extracted `ResQVision_Enhanced` folder.
4. Double-click `run.bat`.
5. The launcher creates `.venv`, installs requirements, starts Flask and opens the browser when the server responds.

### Manual PowerShell commands

Open PowerShell in the folder containing `app.py` and run:

```powershell
py -3 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python app.py
```

Then open <http://127.0.0.1:5000>.

If PowerShell blocks activation, you can skip activation and run the venv interpreter directly:

```powershell
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe app.py
```

Keep the terminal open while using the app. Press `Ctrl+C` to stop Flask.

## Dependencies and connectivity

- Flask 3.x
- Mesa 3.x
- Three.js is loaded from jsDelivr as an ES module; an internet connection is required to load the 3D scene unless the dependency is later vendored locally.
- Google Fonts are optional and loaded from Google Fonts.

## Current refinement notes\n\nThe command-centre scene replays disaster effects when a hazard was triggered from the Mission Planning page, the reset action restores building and civilian visual state, and the overview/zone/resource/report pages refresh from the current mission API state. The event timeline retains up to 200 entries in memory for the active run.\n\n## GitHub upload

Create a new public GitHub repository, then upload the contents of this project folder (not the outer ZIP). Do not upload `.venv`, `__pycache__`, or local machine-specific files. The included `.gitignore` excludes common generated files. Add this README and optionally screenshots of the running project.

## Future scope

A future version could import authorised building/area blueprints, interpret corridors, doors, stairs and entry points, and convert them into a navigable spatial model. This prototype does **not** currently parse architectural drawings, create a real-world digital twin, integrate live GIS or provide operational emergency guidance.


## Latest refinement pass
- Removed the System / Architecture page and its navigation entry entirely.
- Added a dedicated `priority_zones` queue to the mission API. The 3D scene retains all zones, while the dashboard and Zone Explorer show only zones still awaiting dispatch or hazard reassignment.
- Manual dispatch assigns only the selected squad to the selected zone. The simulation does not auto-assign other squads; the operator can select another available squad and zone for a concurrent mission. A squad becomes available again after it completes extraction and returns to base. The roster and squad dropdown show live AVAILABLE / DEPLOYED status.
- Squad assignment remains one squad per zone in the current model; separate squads can work on separate zones concurrently. Ambulances are independently dispatched to different waiting extraction sites when available.
