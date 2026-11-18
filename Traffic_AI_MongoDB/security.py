"""Honest API-key and request-throttling controls for the prototype."""
import os
import time
from functools import wraps
from threading import Lock
from flask import request, jsonify, session

_RATE = {}
_LOCK = Lock()
WINDOW_SECONDS = 10
MAX_REQUESTS = 60


def _keys():
    result = {}
    for env_name, role, label in [
        ('TRAFFIC_ADMIN_API_KEY', 'admin', 'Traffic administrator'),
        ('TRAFFIC_OPERATOR_API_KEY', 'operator', 'Traffic operator'),
        ('TRAFFIC_SENSOR_API_KEY', 'sensor', 'Camera/sensor gateway'),
    ]:
        value = os.getenv(env_name, '').strip()
        if value and not value.startswith('REPLACE_WITH_'):
            result[value] = {'role': role, 'name': label}
    return result


def _is_loopback():
    return request.remote_addr in ('127.0.0.1', '::1', 'localhost')


def require_api_key(f):
    """Allow same-machine demo use; require configured key for remote clients."""
    @wraps(f)
    def decorated(*args, **kwargs):
        now = time.monotonic()
        ip = request.remote_addr or 'unknown'
        with _LOCK:
            history = [t for t in _RATE.get(ip, []) if now - t < WINDOW_SECONDS]
            if len(history) >= MAX_REQUESTS:
                _RATE[ip] = history
                return jsonify({'error': 'Rate limit exceeded. Try again shortly.'}), 429
            history.append(now)
            _RATE[ip] = history
        supplied = request.headers.get('X-API-Key', '')
        auth = request.headers.get('Authorization', '')
        if not supplied and auth.startswith('Bearer '):
            supplied = auth[7:].strip()
        keys = _keys()
        if not supplied and session.get('traffic_user'):
            request.api_client = {'role': session.get('traffic_role', 'viewer'), 'name': session.get('traffic_user')}
            return f(*args, **kwargs)
        if supplied:
            role = keys.get(supplied)
            if not role:
                return jsonify({'error': 'Invalid API key.'}), 401
            request.api_client = role
        elif _is_loopback() and os.getenv('TRAFFIC_REQUIRE_API_KEY', 'false').lower() != 'true':
            request.api_client = {'role': 'local_demo', 'name': 'Local demonstration'}
        else:
            return jsonify({'error': 'API key required for remote access. Configure TRAFFIC_OPERATOR_API_KEY or an appropriate role key.'}), 401
        return f(*args, **kwargs)
    return decorated


def get_security_status():
    keys = _keys()
    return {
        'status': 'API_KEY_CONFIGURED' if keys else 'LOCAL_DEMO_ONLY',
        'rate_limiter_active': True,
        'configured_key_roles': sorted({v['role'] for v in keys.values()}),
        'remote_api_key_required': True,
        'local_demo_access': os.getenv('TRAFFIC_REQUIRE_API_KEY', 'false').lower() != 'true',
        'tls_encryption': 'Not provided by Flask development server; use HTTPS reverse proxy in deployment',
        'notes': ['No built-in user login screen is included.', 'API keys are read from environment variables and are never returned.']
    }


def require_admin(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        client = getattr(request, 'api_client', {})
        if client.get('role') != 'admin':
            return jsonify({'error': 'Administrator role required.'}), 403
        return f(*args, **kwargs)
    return decorated

_LOGIN_ATTEMPTS = {}


def rate_limit_login(f):
    """Simple per-IP login throttle: five attempts per minute."""
    @wraps(f)
    def decorated(*args, **kwargs):
        now = time.monotonic()
        ip = request.remote_addr or 'unknown'
        with _LOCK:
            history = [t for t in _LOGIN_ATTEMPTS.get(ip, []) if now - t < 60]
            if len(history) >= 5:
                _LOGIN_ATTEMPTS[ip] = history
                return jsonify({'error': 'Too many login attempts. Wait one minute and try again.'}), 429
            history.append(now)
            _LOGIN_ATTEMPTS[ip] = history
        return f(*args, **kwargs)
    return decorated


def require_operator(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        client = getattr(request, 'api_client', {})
        if client.get('role') not in ('admin', 'operator', 'local_demo'):
            return jsonify({'error': 'Traffic operator role required.'}), 403
        return f(*args, **kwargs)
    return decorated
