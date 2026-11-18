# AI-Assisted Development Log

Date of this revision: 2026-11-18

| Task | AI-assisted activity | Human review / verification in this package | Evidence and limitation |
|---|---|---|---|
| Source audit | Reviewed uploaded Flask, MongoDB, YOLO/OpenCV, map and dashboard sources | Existing modules and project structure were retained; route and security issues were identified | See `IMPLEMENTATION_REPORT.md`; uploaded archive had no `.git` history |
| Route correctness | Refined Nominatim/OSRM route handling and balanced scoring | Removed artificial midpoint route, fictional saved road graph and fake route-risk reduction; added mocked route tests | `route_optimizer.py`, `tests/test_route_optimizer.py`; live OSRM was not tested in this environment |
| Alert engine | Generated severity helper and MongoDB lifecycle changes | Reviewed thresholds and distinguished risk warning from confirmed accident | `alert_engine.py`, `tests/test_alerts.py`; MongoDB integration test skipped because PyMongo/server unavailable |
| Dashboard alarm | Added visual warning, user-initiated Web Audio, mute, acknowledgement and resolution controls | JavaScript syntax checked; real browser/audio interaction remains to be verified on the project laptop | `static/js/dashboard.js`, `templates/index.html`; no browser automation was available |
| Database/history | Extended MongoDB schema usage, time-series readings, detection summaries, route history and filters | Python syntax checked; persistence integration tests prepared | `database.py`, `tests/test_database.py`; skipped here because PyMongo was not installed |
| Testing/debugging | Created pytest unit and integration test structure; used compile/syntax checks to debug edits | Ran `pytest -q`, Python compile checks, Node syntax checks and HTML parser | See `TEST_RESULTS.md`; 16 passed, 4 skipped in the preparation environment |
| Documentation | Generated/refined phase docs, API notes, model card, deployment instructions and report | Claims were cross-checked against current code and unavailable data sources | See `PHASE_1_REQUIREMENTS.md` through `PHASE_6_TESTING_DEPLOYMENT.md` |

## Prompting methods
- Zero-shot source audit and route-correctness prompts were used (no worked examples included in those prompts).
- The uploaded project does not contain records proving one-shot or few-shot prompt use. Those methods are not claimed as completed.
- IDE autocomplete/code-completion use cannot be verified from the uploaded source archive.
- The ZIP did not contain `.git`; GitHub branches, commits and team collaboration evidence must be retained from the team's actual repository.

## Responsible AI review
AI-generated code was treated as a draft. Human review and local integration tests are still required. No live traffic feed, confirmed accident detector, validated accident probability, calibrated model metrics or production deployment is claimed. Keep secrets out of prompts, screenshots and public repositories.
