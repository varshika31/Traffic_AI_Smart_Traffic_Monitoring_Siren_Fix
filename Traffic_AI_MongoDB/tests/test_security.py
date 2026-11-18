import pytest
pytest.importorskip('flask')
from flask import Flask, jsonify
from security import require_api_key


def test_loopback_demo_access_is_allowed_by_default(monkeypatch):
    monkeypatch.delenv('TRAFFIC_REQUIRE_API_KEY', raising=False)
    app = Flask(__name__)
    @app.get('/protected')
    @require_api_key
    def protected(): return jsonify({'ok': True})
    response = app.test_client().get('/protected')
    assert response.status_code == 200


def test_remote_request_requires_api_key(monkeypatch):
    monkeypatch.setenv('TRAFFIC_REQUIRE_API_KEY', 'true')
    app = Flask(__name__)
    @app.get('/protected')
    @require_api_key
    def protected(): return jsonify({'ok': True})
    response = app.test_client().get('/protected', environ_overrides={'REMOTE_ADDR': '203.0.113.20'})
    assert response.status_code == 401
