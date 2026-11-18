import io
import json
import pytest
from route_optimizer import RouteOptimizer


def test_coordinate_geocoding_accepts_lat_lng():
    optimizer = RouteOptimizer()
    location = optimizer.geocode_exact('17.385, 78.4867')
    assert location['lat'] == pytest.approx(17.385)
    assert location['lng'] == pytest.approx(78.4867)
    assert location['source'] == 'coordinates'


def test_invalid_coordinate_range_is_rejected():
    optimizer = RouteOptimizer()
    with pytest.raises(ValueError):
        optimizer.geocode_candidates('95, 210')


def test_balanced_score_uses_only_available_route_factors():
    optimizer = RouteOptimizer()
    routes = [
        {'distance_km': 10.0, 'duration_min': 20.0},
        {'distance_km': 14.0, 'duration_min': 24.0},
    ]
    scored = optimizer.score_routes(routes)
    assert scored[0]['balanced_score'] > scored[1]['balanced_score']
    assert scored[0]['risk_score'] is None
    assert scored[0]['traffic_data_available'] is False
    assert scored[0]['route_risk_data_available'] is False


def test_equal_route_factors_produce_equal_relative_score():
    optimizer = RouteOptimizer()
    scored = optimizer.score_routes([
        {'distance_km': 10.0, 'duration_min': 20.0},
        {'distance_km': 10.0, 'duration_min': 20.0},
    ])
    assert scored[0]['balanced_score'] == scored[1]['balanced_score']


def test_osrm_geometry_is_converted_to_leaflet_lat_lng(monkeypatch):
    payload = {
        'code': 'Ok',
        'routes': [{'distance': 1500, 'duration': 300,
                    'geometry': {'coordinates': [[79.59, 17.96], [79.60, 17.97]]}}]
    }
    class FakeResponse(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *args): self.close()
    monkeypatch.setattr('route_optimizer.urllib.request.urlopen', lambda *a, **k: FakeResponse(json.dumps(payload).encode()))
    routes = RouteOptimizer().fetch_osrm_driving_route(17.96, 79.59, 17.97, 79.60)
    assert len(routes) == 1
    assert routes[0]['coordinates'][0] == [17.96, 79.59]
    assert routes[0]['distance_km'] == 1.5


def test_no_routes_raises_instead_of_fabricating_route(monkeypatch):
    payload = {'code': 'NoRoute', 'message': 'No route found', 'routes': []}
    class FakeResponse(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *args): self.close()
    monkeypatch.setattr('route_optimizer.urllib.request.urlopen', lambda *a, **k: FakeResponse(json.dumps(payload).encode()))
    with pytest.raises(ValueError, match='No route found'):
        RouteOptimizer().fetch_osrm_driving_route(17.96, 79.59, 17.97, 79.60)


def test_unmapped_sample_camera_slots_are_not_used_as_real_route_locations():
    optimizer = RouteOptimizer()
    assert optimizer._match_node('HYD-01') is None


def test_ambiguous_location_requires_selection(monkeypatch):
    optimizer = RouteOptimizer()
    monkeypatch.setattr(optimizer, 'geocode_candidates', lambda query: [
        {'name': 'Station A', 'display_name': 'Station A, City A', 'lat': 17.0, 'lng': 79.0},
        {'name': 'Station A', 'display_name': 'Station A, City B', 'lat': 18.0, 'lng': 80.0},
    ])
    result = optimizer.predict_between_exact_locations('Station A', '18.1, 80.1')
    assert result['needs_selection'] == 'origin'
    assert len(result['candidates']) == 2


def test_route_result_discloses_unavailable_traffic_and_risk(monkeypatch):
    optimizer = RouteOptimizer()
    def one_candidate(query):
        lat = 17.0 if query == 'Origin' else 18.0
        return [{'name': query, 'display_name': query, 'lat': lat, 'lng': 79.0, 'source': 'test'}]
    monkeypatch.setattr(optimizer, 'geocode_candidates', one_candidate)
    monkeypatch.setattr(optimizer, 'fetch_osrm_driving_route', lambda *args: [
        {'distance_km': 10.0, 'duration_min': 20.0, 'coordinates': [[17.0, 79.0], [18.0, 79.0]]},
        {'distance_km': 12.0, 'duration_min': 18.0, 'coordinates': [[17.0, 79.0], [17.5, 79.2], [18.0, 79.0]]},
    ])
    result = optimizer.predict_between_exact_locations('Origin', 'Destination')
    assert len(result['routes']) == 2
    assert result['balanced_route']['is_recommended'] is True
    assert result['balanced_route']['risk_score'] is None
    assert 'Live traffic data is unavailable' in result['traffic_basis']
