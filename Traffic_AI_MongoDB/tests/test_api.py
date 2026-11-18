import pytest
pytest.importorskip('flask')
pytest.importorskip('pymongo')
pytest.importorskip('ultralytics')
import app as traffic_app
from config import DEFAULT_LOCATIONS, DEFAULT_LOCATION_IDS

@pytest.fixture(autouse=True)
def _allow_local_demo(monkeypatch):
    monkeypatch.setenv('TRAFFIC_REQUIRE_API_KEY', 'false')


def test_predict_rejects_invalid_speed():
    client = traffic_app.app.test_client()
    response = client.post('/api/predict', json={'speed_kmh': 999})
    assert response.status_code == 400


def test_security_status_does_not_expose_api_key_values():
    client = traffic_app.app.test_client()
    response = client.get('/api/security/status')
    assert response.status_code == 200
    text = response.get_data(as_text=True)
    assert 'traffic-admin-key-2026' not in text


def test_route_api_rejects_missing_locations():
    client = traffic_app.app.test_client()
    response = client.post('/api/routes/optimize', json={'origin': '', 'destination': ''})
    assert response.status_code == 400


def test_hyderabad_locations_are_distinct_unverified_references():
    expected_names = {
        'Ameerpet', 'Punjagutta', 'Gachibowli', 'HITEC City',
        'Secunderabad', 'LB Nagar', 'Uppal', 'Mehdipatnam'
    }
    assert {location['name'] for location in DEFAULT_LOCATIONS} == expected_names
    assert {location['id'] for location in DEFAULT_LOCATIONS} == set(DEFAULT_LOCATION_IDS)
    points = {(location['junction_lat'], location['junction_lng']) for location in DEFAULT_LOCATIONS}
    assert len(points) == len(expected_names)
    assert all(location['lat'] is None and location['lng'] is None for location in DEFAULT_LOCATIONS)
    assert all(location['location_verified'] is False for location in DEFAULT_LOCATIONS)


def test_locations_api_returns_configured_locations(monkeypatch):
    configured = [{'id': 'HYD-01', 'name': 'Ameerpet', 'location_verified': False}]
    monkeypatch.setattr(traffic_app, 'DB_READY', True)
    monkeypatch.setattr(traffic_app, 'get_locations', lambda: configured)
    response = traffic_app.app.test_client().get('/api/locations')
    assert response.status_code == 200
    assert response.get_json() == {'locations': configured}


def test_upload_rejects_missing_or_unsupported_video():
    client = traffic_app.app.test_client()
    response = client.post('/api/upload', data={})
    assert response.status_code == 400


def test_start_rejects_unsafe_or_unsupported_video_name():
    client = traffic_app.app.test_client()
    response = client.post('/api/process/start', json={
        'video_source': 'upload', 'video_name': '../secret.txt', 'location_id': 'HYD-01'
    })
    assert response.status_code == 400


def test_alert_api_reports_mongodb_unavailable(monkeypatch):
    monkeypatch.setattr(traffic_app, 'DB_READY', False)
    monkeypatch.setattr(traffic_app, 'init_db', lambda: (_ for _ in ()).throw(RuntimeError('db down')))
    response = traffic_app.app.test_client().get('/api/alerts')
    assert response.status_code == 503
    assert response.get_json() == {'error': 'MongoDB is unavailable', 'alerts': []}


def test_alert_api_returns_database_alerts(monkeypatch):
    database_alerts = [{'id': 42, 'location_name': 'Test camera', 'risk_level': 'HIGH',
                        'risk_score': 76.5, 'message': 'Test fixture', 'status': 'New'}]
    monkeypatch.setattr(traffic_app, 'DB_READY', True)
    monkeypatch.setattr(traffic_app, 'get_alerts', lambda **kwargs: database_alerts)
    response = traffic_app.app.test_client().get('/api/alerts?limit=100&risk_level=HIGH')
    assert response.status_code == 200
    assert response.get_json() == {'alerts': database_alerts}


def test_alert_api_returns_empty_list_when_no_alerts(monkeypatch):
    monkeypatch.setattr(traffic_app, 'DB_READY', True)
    monkeypatch.setattr(traffic_app, 'get_alerts', lambda **kwargs: [])
    response = traffic_app.app.test_client().get('/api/alerts')
    assert response.status_code == 200
    assert response.get_json() == {'alerts': []}


def test_alert_api_rejects_invalid_limit(monkeypatch):
    response = traffic_app.app.test_client().get('/api/alerts?limit=not-a-number')
    assert response.status_code == 400
