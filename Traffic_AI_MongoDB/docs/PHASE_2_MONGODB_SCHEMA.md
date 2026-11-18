# Phase 2 — MongoDB Traffic Database Design

Database: `smart_traffic_db` by default. Configure `MONGODB_URI` and `MONGODB_DATABASE` in `.env`. MongoDB is the only persistence backend; no MySQL or SQLite migration is used.

## Collections
- `users`: username, password hash, role (`admin`, `operator`, `viewer`), active flag and creation timestamp.
- `road_locations`: configured location ID/name, separate approximate junction/locality map-reference coordinates and surveyed camera GPS coordinates (null until verified), speed-limit/incident fields (null until sourced), latest risk/density and active/verification metadata.
- `sessions`: monitoring session, source video name/path, creation time, processing state, processed frame count and aggregate values.
- `analysis_snapshots`: sampled frame-level counts, density, estimated speed, environmental inputs, risk score/level, location and source.
- `traffic_readings`: time-series summary of observed vehicle count, density, approximate speed and risk index.
- `vehicle_detections`: per-snapshot class-count summary. It stores aggregated detections, not every bounding-box coordinate.
- `alerts`: integer alert ID, fingerprint, location, severity, reason, recommendation, New/Acknowledged/Resolved status, acknowledgement/resolution timestamps and last-seen time.
- `route_history`: origin/destination text, route count, recommendation summary and creation timestamp. Full route geometry is returned to the client and is not persisted in the history summary.
- `counters`: atomic integer sequence for alert IDs.

## Indexes
- `sessions.created_at` descending.
- `analysis_snapshots(session_id, frame_number)`, `analysis_snapshots.timestamp`, and `(location_name, timestamp)`.
- `traffic_readings(location_id, timestamp)`.
- `vehicle_detections(session_id, timestamp)`.
- `alerts.timestamp`, `alerts(fingerprint, timestamp)`, `alerts(status, timestamp)`.
- `route_history.created_at`.
- unique `users.username` and `road_locations._id`.

## Data quality and persistence
- Timestamps are generated in UTC.
- Video-derived records carry `source: video`.
- The eight configured Hyderabad entries use OpenStreetMap locality/junction reference points only. Those points are not surveyed camera coordinates and do not imply cameras or feeds are installed. Camera GPS remains null until surveyed and administratively configured.
- Legacy location records are marked inactive rather than deleted, preserving session references and historical snapshot/alert data. Legacy labels are normalized only in API/display output where needed.
- MongoDB indexes and camera slot metadata are initialized at startup without deleting existing sessions/alerts.
- Traffic history uses page-based pagination, with page size capped at 200.
- Alert duplicates use a session/location/type fingerprint and a 3-minute ongoing-incident window. A higher severity resets acknowledgement and creates a new operator notification; clearing the trigger resolves active alerts.

Use MongoDB Compass to inspect the collections. Start the MongoDB Server service before launching a monitoring session.
