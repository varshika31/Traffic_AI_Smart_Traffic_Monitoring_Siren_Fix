# Phase 5 — Map/API Integration and Security

## Route services
- Leaflet renders maps and route geometry.
- OpenStreetMap Nominatim geocodes free-text locations and returns multiple candidates when ambiguous. The UI asks the operator to select the intended match.
- OSRM returns actual drivable route candidates and geometry. No artificial midpoint or synthetic bypass is created.
- OSRM duration is an estimated road-network duration, not a live-traffic ETA.
- Route-specific live congestion and accident history are unavailable. The balanced recommendation therefore uses only available time (30%) and distance (15%) factors, renormalised to 66.7% and 33.3% at the default settings. Weights can be changed with `ROUTE_WEIGHT_TRAFFIC`, `ROUTE_WEIGHT_TIME`, `ROUTE_WEIGHT_RISK` and `ROUTE_WEIGHT_DISTANCE` in `.env`. The configured traffic and route-risk weights remain unavailable until real route-specific data is connected; they are not invented.

Public Nominatim/OSRM endpoints are best-effort and subject to their usage policies, rate limits and service availability. The geocoder caches results and throttles requests.

## API endpoints
- `GET /api/samples`, `POST /api/upload`, `POST /api/process/start|pause|resume|reset|configure`.
- `GET /api/stream`, `GET /api/current_stats`, `POST /api/predict`.
- `GET /api/locations`, `POST /api/locations/<id>/coordinates` (admin key/session required).
- `GET /api/alerts`, `POST /api/alerts/<id>/acknowledge`, `POST /api/alerts/<id>/resolve`.
- `GET /api/history`, `GET /api/history/<session_id>`, `GET /api/export/<session_id>`.
- `GET /api/traffic/history`, `GET /api/analytics/summary`, `GET /api/routes/history`.
- `POST /api/geocode`, `POST /api/routes/optimize`, `GET /api/routes/network`.
- `GET /api/congestion/forecast`, `GET /api/signals/status`, `POST /api/signals/adjust`.
- `GET /api/security/status`, `POST /api/auth/login|logout`, `POST /api/admin/users`.

## Security configuration
Set `TRAFFIC_ADMIN_API_KEY`, `TRAFFIC_OPERATOR_API_KEY`, and/or `TRAFFIC_SENSOR_API_KEY` in `.env` with long random values. Protected endpoints allow same-machine loopback demo access by default; remote access requires a configured key or authenticated user session. Set `TRAFFIC_REQUIRE_API_KEY=true` to require a key even for local access. API keys are never returned by the status endpoint.

User passwords are stored as Werkzeug password hashes. Admin user creation is restricted to the admin API-key role. Use a least-privilege MongoDB user. Never commit `.env` or share credentials.

To set surveyed camera coordinates, send an admin-authenticated request to `POST /api/locations/HYD-01/coordinates` with the `X-API-Key` header set to the admin key and a JSON body containing the actual camera name and surveyed `lat`/`lng`. Do not copy the approximate junction reference coordinates from the map: they are not camera positions, and configuration does not establish that a physical camera or live feed is connected.

The Flask development server is not a production HTTPS server. Production deployment still requires HTTPS reverse proxy, secure cookie configuration, CSRF protection for cookie-authenticated writes, hardened rate limiting, log management and secret rotation. Do not expose the development server directly to the public internet.
