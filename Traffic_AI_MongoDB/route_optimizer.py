"""Global geocoding and real-road route comparison.

Uses public Nominatim and OSRM services. Their public endpoints are best-effort,
rate-limited services; OSRM estimates road-network duration, not live traffic ETA.
No synthetic routes or route-specific safety claims are generated.
"""
from __future__ import annotations
import json
import math
import os
import threading
import time
import urllib.parse
import urllib.request
from config import DEFAULT_LOCATIONS

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
OSRM_URL = "https://router.project-osrm.org/route/v1/driving"
USER_AGENT = "SmartTrafficMonitoringPrototype/1.0 (educational project)"
NOMINATIM_MIN_INTERVAL = 1.1
CACHE_TTL_SECONDS = 3600

class RouteOptimizer:
    @staticmethod
    def _read_weight(name, default):
        try:
            value = float(os.getenv(f'ROUTE_WEIGHT_{name.upper()}', str(default)))
            return value if math.isfinite(value) and value >= 0 else default
        except (TypeError, ValueError):
            return default

    WEIGHTS = {
        "traffic": _read_weight.__func__("traffic", 0.35),
        "time": _read_weight.__func__("time", 0.30),
        "risk": _read_weight.__func__("risk", 0.20),
        "distance": _read_weight.__func__("distance", 0.15),
    }

    def __init__(self):
        self.nodes = {loc['id']: loc for loc in DEFAULT_LOCATIONS if loc.get('lat') is not None and loc.get('lng') is not None}
        self._geo_cache = {}
        self._geo_lock = threading.Lock()
        self._last_geo_request = 0.0

    @staticmethod
    def _valid_coords(lat, lng):
        return (math.isfinite(lat) and math.isfinite(lng)
                and -90 <= lat <= 90 and -180 <= lng <= 180)

    def geocode_candidates(self, query, limit=5):
        """Return candidate matches. Coordinates and saved IDs are handled locally."""
        if query is None or not str(query).strip():
            raise ValueError("Enter a location or latitude, longitude coordinates.")
        q = str(query).strip()
        # Coordinates are interpreted as latitude, longitude.
        if ',' in q:
            parts = q.split(',')
            if len(parts) == 2:
                try:
                    lat, lng = float(parts[0].strip()), float(parts[1].strip())
                    if not self._valid_coords(lat, lng):
                        raise ValueError("Coordinates are outside valid latitude/longitude ranges.")
                    return [{"name": f"Coordinate ({lat:.5f}, {lng:.5f})", "display_name": q,
                             "lat": lat, "lng": lng, "source": "coordinates"}]
                except ValueError as exc:
                    if "outside valid" in str(exc):
                        raise
        node = self._match_node(q)
        if node:
            return [{"name": node['name'], "display_name": node['name'],
                     "lat": float(node['lat']), "lng": float(node['lng']),
                     "source": "saved_camera_location", "location_id": node['id']}]
        cache_key = q.casefold()
        cached = self._geo_cache.get(cache_key)
        if cached and time.time() - cached[0] < CACHE_TTL_SECONDS:
            return cached[1]
        params = urllib.parse.urlencode({"q": q, "format": "jsonv2", "limit": max(1, min(int(limit), 8)), "addressdetails": 1})
        url = f"{NOMINATIM_URL}?{params}"
        # Public Nominatim policy: identify the app and avoid rapid repeat requests.
        with self._geo_lock:
            wait = NOMINATIM_MIN_INTERVAL - (time.time() - self._last_geo_request)
            if wait > 0:
                time.sleep(wait)
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=15) as response:
                    payload = json.loads(response.read().decode("utf-8"))
            except Exception as exc:
                raise ValueError(f"Location search service is unavailable: {exc}") from exc
            finally:
                self._last_geo_request = time.time()
        candidates = []
        for item in payload or []:
            try:
                lat, lng = float(item['lat']), float(item['lon'])
                if not self._valid_coords(lat, lng):
                    continue
                candidates.append({"name": (item.get('name') or item.get('display_name', q).split(',')[0]),
                    "display_name": item.get('display_name', q), "lat": lat, "lng": lng,
                    "source": "nominatim", "osm_type": item.get('osm_type'), "osm_id": item.get('osm_id')})
            except (KeyError, TypeError, ValueError):
                continue
        self._geo_cache[cache_key] = (time.time(), candidates)
        return candidates

    def geocode_exact(self, query, selected=None):
        """Resolve one location; selected may contain coordinates from a chosen candidate."""
        if selected:
            try:
                lat, lng = float(selected['lat']), float(selected['lng'])
                if not self._valid_coords(lat, lng):
                    raise ValueError
                return {"name": str(selected.get('name') or query), "full_address": str(selected.get('display_name') or query),
                        "lat": lat, "lng": lng, "source": selected.get('source', 'selected_candidate')}
            except (KeyError, TypeError, ValueError):
                raise ValueError("Selected location coordinates are invalid.")
        candidates = self.geocode_candidates(query)
        if not candidates:
            return None
        # If there are multiple plausible matches, require user selection rather than guessing.
        if len(candidates) > 1:
            return {"needs_selection": True, "candidates": candidates}
        c = candidates[0]
        return {"name": c['name'], "full_address": c['display_name'], "lat": c['lat'], "lng": c['lng'],
                "source": c.get('source'), "location_id": c.get('location_id')}

    def fetch_osrm_driving_route(self, lat1, lng1, lat2, lng2):
        if not all(self._valid_coords(float(a), float(b)) for a, b in [(lat1, lng1), (lat2, lng2)]):
            raise ValueError("Invalid route coordinates.")
        coords = f"{lng1},{lat1};{lng2},{lat2}"
        params = urllib.parse.urlencode({"overview": "full", "geometries": "geojson", "alternatives": "true", "steps": "false"})
        req = urllib.request.Request(f"{OSRM_URL}/{coords}?{params}", headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=25) as response:
                data = json.loads(response.read().decode("utf-8"))
        except Exception as exc:
            raise ValueError(f"Road routing service is unavailable: {exc}") from exc
        if data.get('code') != 'Ok' or not data.get('routes'):
            raise ValueError(data.get('message') or "No drivable road route was found between these locations.")
        routes, seen = [], set()
        for route in data['routes']:
            raw = route.get('geometry', {}).get('coordinates', [])
            if len(raw) < 2:
                continue
            # OSRM returns [longitude, latitude]; Leaflet uses [latitude, longitude].
            path = [[float(p[1]), float(p[0])] for p in raw if len(p) >= 2]
            key = (round(float(route.get('distance', 0)), -1), round(float(route.get('duration', 0)), -1), len(path))
            if key in seen:
                continue
            seen.add(key)
            routes.append({"distance_km": round(float(route['distance']) / 1000, 2),
                           "duration_min": round(float(route['duration']) / 60, 1), "coordinates": path})
        if not routes:
            raise ValueError("The routing service returned no usable route geometry.")
        return routes

    @staticmethod
    def _normalised_cost(values):
        if not values:
            return []
        low, high = min(values), max(values)
        if math.isclose(low, high):
            return [0.5] * len(values)
        return [(v - low) / (high - low) for v in values]

    def score_routes(self, routes):
        """Score only route-specific factors actually supplied by OSRM.

        Live congestion and route-specific crash records are unavailable from the
        configured services, so their weights are excluded and remaining weights
        are renormalised. This is a transparent time/distance recommendation.
        """
        times = [r['duration_min'] for r in routes]
        distances = [r['distance_km'] for r in routes]
        time_cost = self._normalised_cost(times)
        distance_cost = self._normalised_cost(distances)
        active_weight = self.WEIGHTS['time'] + self.WEIGHTS['distance']
        if active_weight <= 0:
            raise ValueError('At least one of ROUTE_WEIGHT_TIME or ROUTE_WEIGHT_DISTANCE must be greater than zero.')
        for i, route in enumerate(routes):
            raw = (self.WEIGHTS['time'] * time_cost[i] + self.WEIGHTS['distance'] * distance_cost[i]) / active_weight
            route.update({"route_number": i + 1, "route_label": "Fastest available" if i == 0 else f"Alternative {i}",
                "balanced_score": round((1.0 - raw) * 100, 1), "traffic_data_available": False,
                "route_risk_data_available": False, "risk_score": None, "risk_category": "UNAVAILABLE",
                "score_factors": {"time_cost_normalised": round(time_cost[i], 3),
                                  "distance_cost_normalised": round(distance_cost[i], 3),
                                  "traffic": "unavailable", "route_specific_accident_risk": "unavailable"}})
        return routes

    def predict_between_exact_locations(self, origin_input, destination_input, weather='Clear', road_condition='Normal', visibility='Clear', speed_kmh=65.0, density='Medium', use_ml=False, origin_selected=None, destination_selected=None):
        origin = self.geocode_exact(origin_input, origin_selected)
        destination = self.geocode_exact(destination_input, destination_selected)
        if origin and origin.get('needs_selection'):
            return {"needs_selection": "origin", "candidates": origin['candidates'], "error": "Select the correct starting location."}
        if destination and destination.get('needs_selection'):
            return {"needs_selection": "destination", "candidates": destination['candidates'], "error": "Select the correct destination."}
        if not origin or not destination:
            return {"error": "Could not find one or both locations. Try a fuller address, landmark name, or latitude, longitude."}
        if abs(origin['lat'] - destination['lat']) < 1e-7 and abs(origin['lng'] - destination['lng']) < 1e-7:
            return {"error": "Origin and destination resolve to the same point."}
        try:
            routes = self.score_routes(self.fetch_osrm_driving_route(origin['lat'], origin['lng'], destination['lat'], destination['lng']))
        except ValueError as exc:
            return {"error": str(exc)}
        routes.sort(key=lambda r: (r['duration_min'], r['distance_km']))
        for i, r in enumerate(routes, start=1):
            r['route_number'] = i
            r['route_label'] = "Fastest available" if i == 1 else f"Alternative {i-1}"
            r['color'] = ['#06b6d4', '#a78bfa', '#f59e0b', '#e879f9'][min(i-1, 3)]
            r['path_coordinates'] = r.pop('coordinates')
            r['travel_time_min'] = r['duration_min']
            r['path_names'] = [origin['name'], destination['name']]
        # Highest balanced score is the recommendation, but the UI must show the missing inputs.
        recommended = max(routes, key=lambda r: r['balanced_score'])
        for route in routes:
            route['is_recommended'] = route is recommended
        fastest = min(routes, key=lambda r: r['duration_min'])
        active_weight = self.WEIGHTS['time'] + self.WEIGHTS['distance']
        alternatives = [r for r in routes if r is not recommended]
        return {"origin": origin, "destination": destination, "routes": routes,
            "fastest_route": fastest, "balanced_route": recommended,
            "recommended_route": recommended, "alternative_route": alternatives[0] if alternatives else None,
            "safest_route": None, "distance_km": fastest['distance_km'],
            "recommendation_basis": (f"Balanced score uses available OSRM travel time ({self.WEIGHTS['time']:.0%}) and distance ({self.WEIGHTS['distance']:.0%}) factors, renormalised over available factors. Live traffic ({self.WEIGHTS['traffic']:.0%}) and route-specific accident risk ({self.WEIGHTS['risk']:.0%}) are unavailable and are not fabricated."),
            "configured_weights": dict(self.WEIGHTS), "active_weights_after_renormalisation": {"time": self.WEIGHTS['time']/active_weight, "distance": self.WEIGHTS['distance']/active_weight},
            "risk_basis": "No route-specific accident-risk dataset is connected. A separate camera risk index must not be presented as route-specific risk.",
            "traffic_basis": "Live traffic data is unavailable. OSRM duration is a road-network estimate, not a live-traffic ETA.",
            "travel_time_basis": "Estimated from OSRM road-network routing; not live traffic.",
            "detour_recommended": recommended is not fastest,
            "detour_advisory": ("The balanced score selected a different available route based on estimated time and distance. Live traffic and route-specific safety data are unavailable." if recommended is not fastest else None)}

    def _match_node(self, text):
        t = str(text).strip().casefold()
        for node in self.nodes.values():
            if t == node['id'].casefold() or t == node['name'].casefold():
                return node
        return None

    def get_network_topology(self, live_risk_map=None, live_density_map=None):
        # The old hard-coded SF road graph was fictional and is intentionally retired.
        return {"nodes": [], "edges": [], "notice": "No verified road-network dataset is configured. Use global OSRM route search for actual road routes."}

route_optimizer = RouteOptimizer()
