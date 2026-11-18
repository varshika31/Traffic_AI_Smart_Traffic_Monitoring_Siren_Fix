# AI-Powered Smart Traffic Monitoring and Accident Prediction System

This package is an improvement of the uploaded Flask/MongoDB/YOLO traffic project. It preserves the existing dashboard and video-processing pipeline while correcting route assumptions, extending MongoDB history, and adding an operator alert/siren workflow.

## Main features
- YOLOv8/OpenCV vehicle detection for supported vehicle classes.
- Centroid tracking, per-frame class counts (cars, motorcycles, buses, trucks, bicycles) and prototype occupancy-based density.
- Explainable heuristic traffic-risk index and prototype congestion/signal simulation.
- MongoDB sessions, analysis snapshots, traffic readings, vehicle detection summaries, alerts and route history.
- HIGH/CRITICAL operator notifications, user-enabled browser siren, mute, acknowledgement, resolution, duplicate suppression and severity escalation.
- Global Nominatim location search with candidate selection for ambiguous matches.
- Actual OSRM road-route geometry only; no fake midpoint routes or fictional saved US road network.
- Balanced route recommendation based on available OSRM time/distance factors, with unavailable live-traffic and route-specific crash-risk factors disclosed.
- Leaflet map, filtered traffic history, analytics summary and CSV session export.
- API-key roles, password-hashed operator accounts, input validation and request throttling.

## Important prototype limitations
- OSRM duration is a road-network estimate, not live traffic ETA.
- Route-specific congestion and accident-risk data are not connected. The configured 35% traffic and 20% route-risk weights are unavailable; the active time/distance weights are renormalised and shown in the UI.
- The risk score is a heuristic index, not a validated accident probability. The optional Decision Tree uses synthetic examples.
- No confirmed collision detector or real accident hotspot dataset is included. A high-risk alarm is not an accident confirmation.
- Vehicle speed is approximate and requires calibration. The current project exposes one project-wide meters-per-pixel setting, not separate camera profiles. When no track speed is available, the UI shows N/A.
- Seed camera slots have no GPS coordinates. Configure verified coordinates through the admin endpoint before expecting camera markers on the map.
- Signal timing is simulated; no physical traffic signal hardware is controlled.

## Requirements
Recommended: Windows 10/11, Python 3.11 or 3.12 (Python 3.13 may work when compatible PyTorch/Ultralytics wheels are available), MongoDB Community Server, and internet access for Nominatim/OSRM/OSM map tiles. MongoDB Compass is optional. The YOLO weights file `yolov8n.pt` is included.

## Windows setup
1. Extract the ZIP to a normal folder (not inside another ZIP).
2. Install/start MongoDB Community Server. MongoDB Compass can connect to `mongodb://127.0.0.1:27017`.
3. Double-click `setup.bat` or run it from a terminal. It creates `.venv`, installs `requirements.txt`, and copies `.env.example` to `.env`.
4. Open `.env`. Keep the local URI for local MongoDB. Replace `FLASK_SECRET_KEY` and API key placeholders with long random values if you plan to use account/API-key features. Never upload `.env`.
5. Double-click `run.bat`.
6. Open `http://127.0.0.1:5000`.

If setup fails, run commands individually in PowerShell:
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
python check_mongodb.py
python app.py
```

## Siren controls
1. Open the dashboard and click **Enable siren** once. Browsers block automatic audio until a user gesture.
2. HIGH alerts play a short tone. CRITICAL alerts repeat until acknowledged or muted.
3. Mute affects sound only; visual alerts remain visible.
4. Use **Acknowledge** to record operator acknowledgement. Use **Mark resolved** when the incident condition is cleared.
5. The alarm is based on measured prototype risk/density thresholds. It does not mean an accident has occurred.

## Route planner
Enter any city, address, station, landmark or `latitude, longitude`. If multiple geocoding candidates are returned, choose the correct result when prompted. The route map plots all route geometries returned by OSRM. If OSRM returns one route, the app shows one route; it does not invent a bypass.

The balanced recommendation currently compares OSRM estimated duration and distance. Live traffic (35%) and route-specific accident risk (20%) are unavailable, so they are excluded and remaining weights are renormalised. Configure the initial weights through the `ROUTE_WEIGHT_*` values in `.env`. A balanced score is a relative comparison among returned routes, not a safety score.

## API security
Protected route/admin endpoints allow loopback access for local demo use by default. Remote access requires a configured API key or authenticated user session. Configure role keys in `.env`; set `TRAFFIC_REQUIRE_API_KEY=true` to require keys even on loopback. Admin user creation requires the admin key. Do not expose Flask's development server to the public internet. Production requires HTTPS, a production WSGI server, CSRF protection for cookie-authenticated writes, secure cookies, stronger deployment rate limiting and secret rotation.

## Documentation
- `docs/PHASE_1_REQUIREMENTS.md`
- `docs/REQUIREMENTS_TRACEABILITY.md`
- `docs/PHASE_2_MONGODB_SCHEMA.md`
- `docs/PHASE_3_AI_MODEL_CARD.md`
- `docs/PHASE_4_DASHBOARD_ALERTS.md`
- `docs/PHASE_5_SECURITY_AND_APIS.md`
- `docs/PHASE_6_TESTING_DEPLOYMENT.md`
- `docs/AI_ASSISTED_CODING_EVIDENCE.md`
- `docs/IMPLEMENTATION_REPORT.md`
- `TEST_RESULTS.md`

## Tests
Run:
```powershell
.\.venv\Scripts\Activate.ps1
pytest -q
```
Tests that require optional dependencies, a running MongoDB instance, a real YOLO model or external services must be run in the configured environment. A skipped test is not a passing test. Record actual output in `TEST_RESULTS.md`.

## Run files
- `run.bat`: starts Flask using the virtual environment.
- `setup.bat`: creates the environment and installs dependencies.
- `check_mongodb.py`: checks local/Atlas MongoDB connectivity.
- `scripts/manual_api_smoke_test.py`: checks the local running API; use `--route` to also call Nominatim/OSRM.
