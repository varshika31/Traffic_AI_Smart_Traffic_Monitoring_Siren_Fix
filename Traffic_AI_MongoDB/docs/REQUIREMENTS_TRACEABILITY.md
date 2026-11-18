# Requirements Traceability Matrix

| Requirement | Implementation | Test / verification | Status / caveat |
|---|---|---|---|
| Vehicle detection | `cv_engine.py`, `config.py` | `tests/test_vehicle_detection.py` | Requires YOLO weights and video runtime |
| Vehicle tracking | `cv_engine.py` (`VehicleTracker`) | `tests/test_vehicle_detection.py` | Centroid tracking; not a multi-camera identity system |
| Density estimation | `cv_engine.py` | `tests/test_vehicle_detection.py` | Count + bounding-box occupancy heuristic |
| Accident-risk index | `accident_predictor.py` | `tests/test_accident_predictor.py` | Not validated accident probability |
| Alert severity | `alert_engine.py`, `cv_engine.py` | `tests/test_alerts.py` | Prototype thresholds |
| Alert persistence/lifecycle | `database.py`, `/api/alerts` | `tests/test_alerts.py` | Requires MongoDB integration run |
| Global geocoding | `route_optimizer.py`, `/api/geocode` | `tests/test_route_optimizer.py` | Nominatim availability/rate policy applies |
| Actual road routes | `route_optimizer.py`, `/api/routes/optimize`, `static/js/map.js` | `tests/test_route_optimizer.py` | OSRM estimate; no live traffic |
| Route history | `database.py`, `/api/routes/history` | MongoDB integration check | Requires MongoDB |
| Traffic history pagination | `database.py`, `/api/traffic/history` | MongoDB integration check | Page size capped at 200 |
| Analytics | `database.py`, `/api/analytics/summary` | MongoDB integration check | Aggregated from this system's recorded snapshots |
| Admin/operator roles | `database.py`, `/api/auth/login`, `/api/admin/users`, `security.py` | API/manual verification | Admin user creation requires admin API key |
| Verified camera GPS | `/api/locations/<id>/coordinates` | API/manual verification | No coordinates are fabricated in seed data |
| Testing/deployment | `tests/`, `README.md`, `PHASE_6_TESTING_DEPLOYMENT.md` | `pytest -q` | Integration tests require installed dependencies and local MongoDB |
