# Test Results — Package Preparation Run

Date: 2026-11-18 (UTC environment)

## Executed in the packaging environment

| Check | Result |
|---|---|
| `pytest -q` | **16 passed, 4 skipped** |
| `python -m py_compile *.py tests/*.py` | Passed |
| `node --check static/js/dashboard.js` | Passed |
| `node --check static/js/map.js` | Passed |
| Python HTML parser on `templates/index.html` | Passed |

## Why four tests were skipped

The package-preparation environment did not have Flask, PyMongo or Ultralytics installed. Therefore the database integration test, Flask API/security tests and YOLO tracker runtime test were skipped by their dependency checks. MongoDB was not started, YOLO video processing was not run, and external Nominatim/OSRM routing was not live-tested here.

## Required verification on the project laptop

After running `setup.bat` and starting MongoDB, run `pytest -q`, then follow the integration checklist in `docs/PHASE_6_TESTING_DEPLOYMENT.md`. Replace this record with the actual local output if it differs. A skipped integration test is not evidence of a working feature.
