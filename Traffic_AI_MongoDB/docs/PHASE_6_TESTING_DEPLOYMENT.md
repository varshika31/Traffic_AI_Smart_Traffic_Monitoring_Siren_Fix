# Phase 6 — Testing and Deployment

## Automated tests
Run `pytest -q` from the project root. Pure logic tests cover alert severity and route scoring/coordinate validation. Tests requiring optional runtime packages or a live MongoDB instance are marked to skip when those prerequisites are absent. A skipped test is not a pass.

## Manual integration checklist
- [ ] Start MongoDB Server and confirm `python check_mongodb.py` succeeds.
- [ ] Install dependencies and confirm the YOLO model file exists.
- [ ] Start the dashboard and open a bundled sample video.
- [ ] Confirm vehicle detections, counts and density are visible.
- [ ] Confirm traffic readings, detection summaries and snapshots appear in MongoDB.
- [ ] Trigger a test high/critical risk condition; enable sound with a click; verify visual warning, short/repeating tone, acknowledgement, mute and resolution.
- [ ] Confirm duplicate suppression and severity escalation.
- [ ] Search global locations; select a correct match if multiple results appear.
- [ ] Confirm only actual OSRM-returned routes are plotted and route risk/live traffic show unavailable.
- [ ] Configure verified camera GPS coordinates using the admin endpoint and confirm a camera marker appears.
- [ ] Test invalid upload, invalid coordinates, no route, unavailable MongoDB and missing API key from a remote client.
- [ ] Restart Flask and confirm persisted records remain in MongoDB.

## Local setup (Windows)
1. Install Python 3.10–3.12 (recommended), MongoDB Community Server and MongoDB Compass (optional GUI).
2. Run `setup.bat` from this project directory.
3. Copy `.env.example` to `.env` if setup did not create it. Configure local MongoDB URI and random API keys.
4. Start MongoDB Server.
5. Run `run.bat` and open `http://127.0.0.1:5000`.

## Results policy
No complete integration test run is claimed by this ZIP. The environment used to prepare it did not contain Flask, PyMongo or Ultralytics and did not have a MongoDB service or external routing access. Record the actual output from your own machine in `TEST_RESULTS.md` after installation. Do not state 100% pass unless every listed test actually passes.
