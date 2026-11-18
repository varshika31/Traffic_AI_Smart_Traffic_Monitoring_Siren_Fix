"""Manual smoke test for a running local Flask server.

Run from the project root after MongoDB is started and the dashboard is running:
    python scripts/manual_api_smoke_test_legacy.py
Optional: add --route to test an actual Nominatim/OSRM route lookup.
"""
import json
import sys
import urllib.request
import urllib.error

BASE = 'http://127.0.0.1:5000'

def check(name, path, method='GET', payload=None):
    request = urllib.request.Request(BASE + path, method=method)
    if payload is not None:
        request.add_header('Content-Type', 'application/json')
        data = json.dumps(payload).encode()
    else:
        data = None
    try:
        with urllib.request.urlopen(request, data=data, timeout=10) as response:
            body = response.read()
            print(f'[{response.status}] {name}: {len(body)} bytes')
            return response.status, body
    except urllib.error.HTTPError as exc:
        print(f'[{exc.code}] {name}: {exc.read().decode(errors="replace")[:300]}')
        return exc.code, b''
    except Exception as exc:
        print(f'[ERROR] {name}: {exc}')
        return None, b''


def main():
    checks = [
        ('Dashboard', '/', 'GET', None),
        ('Samples', '/api/samples', 'GET', None),
        ('Live telemetry', '/api/current_stats', 'GET', None),
        ('Security status', '/api/security/status', 'GET', None),
        ('Camera locations', '/api/locations', 'GET', None),
        ('Alerts', '/api/alerts', 'GET', None),
        ('Monitoring sessions', '/api/history', 'GET', None),
        ('Traffic history', '/api/traffic/history', 'GET', None),
        ('Analytics summary', '/api/analytics/summary', 'GET', None),
        ('Route history', '/api/routes/history', 'GET', None),
        ('Congestion forecast', '/api/congestion/forecast', 'GET', None),
        ('Signal simulation', '/api/signals/status', 'GET', None),
    ]
    failures = 0
    for name, path, method, payload in checks:
        status, _ = check(name, path, method, payload)
        if status is None or status >= 500:
            failures += 1
    if '--route' in sys.argv:
        check('External route lookup', '/api/routes/optimize', 'POST',
              {'origin': 'Warangal Railway Station, Warangal, Telangana, India',
               'destination': 'Warangal Bus Station, Warangal, Telangana, India'})
    print(f'\nSmoke checks with server errors: {failures}')
    print('A 503 response indicates MongoDB is not ready; a route error may indicate an external service outage.')
    raise SystemExit(1 if failures else 0)

if __name__ == '__main__':
    main()
