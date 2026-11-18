"""
AI-Powered Smart Traffic Monitoring and Accident Prediction System
Flask Backend Application Server & REST API Gateway
Author: Project Author
GitHub Repository: AI-Smart-Traffic-Monitoring
"""

import os
import time
import uuid
import csv
import io
from flask import Flask, render_template, request, jsonify, Response, send_file, session
from pymongo.errors import PyMongoError
from werkzeug.utils import secure_filename

from config import (
    UPLOAD_DIR, SAMPLE_DIR, DEFAULT_LOCATION_ID, DEFAULT_LOCATION_IDS
)
from database import (
    init_db, create_session, get_all_sessions, get_session_summary,
    get_session_snapshots, get_locations, get_alerts, acknowledge_alert, resolve_alert, record_route_search, create_user, authenticate_user, get_traffic_history, get_route_history, get_analytics_summary, update_location_coordinates
)
from cv_engine import pipeline
from accident_predictor import predictor
from route_optimizer import route_optimizer
from congestion_signal_engine import congestion_signal_engine
from security import require_api_key, require_admin, require_operator, rate_limit_login, get_security_status

app = Flask(__name__)
_configured_secret = os.getenv('FLASK_SECRET_KEY', '')
app.secret_key = _configured_secret if len(_configured_secret) >= 32 and not _configured_secret.startswith('REPLACE_WITH_') else os.urandom(32)
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['SESSION_COOKIE_SECURE'] = os.getenv('COOKIE_SECURE', 'false').lower() == 'true'
app.config['UPLOAD_FOLDER'] = UPLOAD_DIR
app.config['MAX_CONTENT_LENGTH'] = 250 * 1024 * 1024  # 250 MB max

ALLOWED_EXTENSIONS = {'mp4', 'avi', 'mov', 'webm', 'mkv'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Keep the web app importable when MongoDB is temporarily unavailable.
DB_READY = False
try:
    init_db()
    DB_READY = True
except Exception as db_error:
    print(f"MongoDB is not ready yet: {db_error}")

def require_database():
    global DB_READY
    if DB_READY:
        return True
    try:
        init_db()
        DB_READY = True
        return True
    except Exception as db_error:
        app.logger.warning('MongoDB initialization retry failed: %s', db_error)
        return False

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/samples', methods=['GET'])
def list_samples():
    """Return available pre-loaded sample videos."""
    samples = [
        {
            'id': 'traffic_sample_highway.mp4',
            'name': 'Benchmark Multi-lane Traffic Video',
            'filename': 'traffic_sample_highway.mp4',
            'recommended_weather': 'Clear',
            'recommended_road': 'Normal',
            'recommended_visibility': 'Auto',
            'description': 'Benchmark footage only; it is not filmed at an Ameerpet camera or signal.'
        },
        {
            'id': 'traffic_sample_city.mp4',
            'name': 'Benchmark Urban Traffic Video',
            'filename': 'traffic_sample_city.mp4',
            'recommended_weather': 'Clear',
            'recommended_road': 'Normal',
            'recommended_visibility': 'Auto',
            'description': 'Benchmark footage only; it is not filmed at the selected Hyderabad location.'
        },
        {
            'id': 'traffic_sample_rain_storm.mp4',
            'name': 'Benchmark Rain Traffic Video',
            'filename': 'traffic_sample_rain_storm.mp4',
            'recommended_weather': 'Heavy rain',
            'recommended_road': 'Wet',
            'recommended_visibility': 'Obstructed',
            'description': 'Benchmark footage only; it is not filmed at the selected Hyderabad location.'
        }
    ]
    return jsonify({'samples': samples})

@app.route('/api/upload', methods=['POST'])
@require_api_key
@require_operator
def upload_video():
    """Handle custom traffic video upload."""
    if 'video' not in request.files:
        return jsonify({'error': 'No video file part in request'}), 400
    file = request.files['video']
    if file.filename == '':
        return jsonify({'error': 'No selected video file'}), 400

    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        if not filename:
            return jsonify({'error': 'The uploaded filename is invalid.'}), 400
        unique_name = f"{uuid.uuid4().hex[:12]}_{filename}"
        save_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_name)
        file.save(save_path)
        return jsonify({
            'success': True,
            'filename': unique_name,
            'display_name': filename
        })
    else:
        return jsonify({'error': f'Unsupported file format. Supported: {", ".join(ALLOWED_EXTENSIONS)}'}), 400

@app.route('/api/process/start', methods=['POST'])
@require_api_key
@require_operator
def start_processing():
    """Start or switch video processing session."""
    data = request.get_json() or {}
    video_source = data.get('video_source', 'sample')  # 'sample' or 'upload'
    video_name = data.get('video_name', 'traffic_sample_highway.mp4')
    location_id = data.get('location_id', DEFAULT_LOCATION_ID)
    weather = data.get('weather', 'Clear')
    road_condition = data.get('road_condition', 'Normal')
    visibility = data.get('visibility', 'Auto')
    use_ml = bool(data.get('use_ml', False))
    if weather not in {'Clear', 'Rain', 'Fog', 'Heavy rain'}:
        return jsonify({'error': 'Unsupported weather value.'}), 400
    if road_condition not in {'Normal', 'Wet', 'Damaged', 'Potholes', 'Potholes or other hazards'}:
        return jsonify({'error': 'Unsupported road_condition value.'}), 400
    if visibility not in {'Auto', 'Clear', 'Moderate', 'Obstructed'}:
        return jsonify({'error': 'Unsupported visibility value.'}), 400
    if location_id not in DEFAULT_LOCATION_IDS:
        return jsonify({'error': 'Unknown camera location ID.'}), 400

    # Resolve full video path
    video_name = secure_filename(os.path.basename(str(video_name)))
    if not video_name or not allowed_file(video_name):
        return jsonify({'error': 'Invalid video filename or extension.'}), 400
    if video_source == 'upload':
        video_path = os.path.join(app.config['UPLOAD_FOLDER'], video_name)
        if not os.path.exists(video_path):
            return jsonify({'error': f"Uploaded file {video_name} not found"}), 404
    elif video_source == 'sample':
        video_path = os.path.join(SAMPLE_DIR, video_name)
        if not os.path.isfile(video_path):
            return jsonify({'error': f'Sample video {video_name} was not found.'}), 404
    else:
        return jsonify({'error': 'video_source must be sample or upload.'}), 400

    session_id = f"SES-{uuid.uuid4().hex[:8].upper()}"
    if not require_database():
        return jsonify({'error': 'MongoDB is unavailable. Start MongoDB and check MONGODB_URI.'}), 503
    locations = {loc['id']: loc['name'] for loc in get_locations()}
    location_name = locations.get(location_id, 'Unconfigured monitoring location')
    create_session(session_id, video_name, video_path, location_id=location_id, location_name=location_name)

    pipeline.configure_environment(
        weather=weather,
        road_condition=road_condition,
        visibility=visibility,
        location_id=location_id,
        location_name=location_name,
        use_ml=use_ml
    )
    try:
        pipeline.start(
            video_path=video_path,
            session_id=session_id,
            location_id=location_id,
            location_name=location_name,
            weather=weather,
            road_cond=road_condition,
            visibility=visibility
        )
    except ValueError as exc:
        from database import update_session
        update_session(session_id, processed_frames=0, status='failed')
        return jsonify({'error': str(exc)}), 400

    return jsonify({
        'success': True,
        'session_id': session_id,
        'video_name': video_name,
        'location_name': location_name
    })

@app.route('/api/process/pause', methods=['POST'])
@require_api_key
@require_operator
def pause_processing():
    pipeline.pause()
    return jsonify({'success': True, 'is_paused': True})

@app.route('/api/process/resume', methods=['POST'])
@require_api_key
@require_operator
def resume_processing():
    pipeline.resume()
    return jsonify({'success': True, 'is_paused': False})

@app.route('/api/process/reset', methods=['POST'])
@require_api_key
@require_operator
def reset_processing():
    pipeline.reset()
    return jsonify({'success': True})

@app.route('/api/process/configure', methods=['POST'])
@require_api_key
@require_operator
def configure_environment():
    """Dynamically update weather, road conditions, or ML toggle without restarting."""
    data = request.get_json() or {}
    if data.get('weather') is not None and data.get('weather') not in {'Clear', 'Rain', 'Fog', 'Heavy rain'}:
        return jsonify({'error': 'Unsupported weather value.'}), 400
    if data.get('road_condition') is not None and data.get('road_condition') not in {'Normal', 'Wet', 'Damaged', 'Potholes', 'Potholes or other hazards'}:
        return jsonify({'error': 'Unsupported road_condition value.'}), 400
    if data.get('visibility') is not None and data.get('visibility') not in {'Auto', 'Clear', 'Moderate', 'Obstructed'}:
        return jsonify({'error': 'Unsupported visibility value.'}), 400
    pipeline.configure_environment(
        weather=data.get('weather'),
        road_condition=data.get('road_condition'),
        visibility=data.get('visibility'),
        location_id=data.get('location_id'),
        location_name=data.get('location_name'),
        use_ml=data.get('use_ml')
    )
    return jsonify({'success': True, 'status': pipeline.get_status()})

def generate_mjpeg():
    """Generator for MJPEG stream response."""
    while True:
        frame_bytes = pipeline.get_latest_jpeg()
        if frame_bytes is not None:
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
        time.sleep(0.04)

@app.route('/api/stream')
@require_api_key
def video_stream():
    """Live video stream with annotated YOLO bounding boxes and HUD."""
    return Response(generate_mjpeg(), mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/api/current_stats')
@require_api_key
def current_stats():
    """Fetch live telemetry for dashboard charts and widgets."""
    return jsonify(pipeline.get_status())

@app.route('/api/predict', methods=['POST'])
def predict_accident_risk():
    """Interactive Accident Risk Prediction Endpoint."""
    data = request.get_json() or {}
    density = data.get('density', 'Medium')
    try:
        speed_kmh = float(data.get('speed_kmh', 60.0))
        if not (0 <= speed_kmh <= 250):
            raise ValueError
    except (TypeError, ValueError):
        return jsonify({'error': 'speed_kmh must be a number between 0 and 250.'}), 400
    visibility = data.get('visibility', 'Clear')
    weather = data.get('weather', 'Clear')
    road_condition = data.get('road_condition', 'Normal')
    if weather not in {'Clear', 'Rain', 'Fog', 'Heavy rain'} or road_condition not in {'Normal', 'Wet', 'Damaged', 'Potholes', 'Potholes or other hazards'} or visibility not in {'Clear', 'Moderate', 'Obstructed', 'Auto'}:
        return jsonify({'error': 'Unsupported weather, road_condition or visibility value.'}), 400
    location_name = str(data.get('location_name', 'Unassigned simulation (no monitoring location)'))[:160]
    use_ml = bool(data.get('use_ml', False))

    if use_ml:
        result = predictor.predict_ml(density, speed_kmh, visibility, weather, road_condition, location_name)
    else:
        result = predictor.predict_rule_based(density, speed_kmh, visibility, weather, road_condition, location_name)

    return jsonify(result)

@app.route('/api/auth/login', methods=['POST'])
@rate_limit_login
def login_user():
    data = request.get_json(silent=True) or {}
    username = str(data.get('username', '')).strip()
    password = data.get('password', '')
    if not isinstance(password, str) or len(password) > 1024:
        return jsonify({'error': 'Password must be a string of at most 1024 characters.'}), 400
    if not username or not password:
        return jsonify({'error': 'Username and password are required.'}), 400
    if not require_database():
        return jsonify({'error': 'MongoDB is unavailable.'}), 503
    user = authenticate_user(username, password)
    if not user:
        return jsonify({'error': 'Invalid username or password.'}), 401
    session.clear()
    session['traffic_user'] = user['username']
    session['traffic_role'] = user['role']
    return jsonify({'success': True, 'username': user['username'], 'role': user['role']})

@app.route('/api/auth/logout', methods=['POST'])
def logout_user():
    session.pop('traffic_user', None)
    session.pop('traffic_role', None)
    return jsonify({'success': True})

@app.route('/api/admin/users', methods=['POST'])
@require_api_key
@require_admin
def create_operator_user():
    data = request.get_json(silent=True) or {}
    try:
        username = create_user(data.get('username'), data.get('password'), data.get('role', 'operator'))
        return jsonify({'success': True, 'username': username}), 201
    except ValueError as exc:
        return jsonify({'error': str(exc)}), 400

@app.route('/api/locations/<location_id>/coordinates', methods=['POST'])
@require_api_key
@require_admin
def set_location_coordinates(location_id):
    data = request.get_json(silent=True) or {}
    try:
        lat = float(data.get('lat')); lng = float(data.get('lng'))
        if not (-90 <= lat <= 90 and -180 <= lng <= 180):
            raise ValueError('Coordinates are outside valid ranges.')
    except (TypeError, ValueError) as exc:
        return jsonify({'error': str(exc) or 'Valid latitude and longitude are required.'}), 400
    name = str(data.get('name') or location_id).strip()[:160]
    if not name:
        return jsonify({'error': 'Camera location name is required.'}), 400
    if not require_database():
        return jsonify({'error': 'MongoDB is unavailable.'}), 503
    changed = update_location_coordinates(location_id, name, lat, lng)
    if not changed:
        return jsonify({'error': 'Camera location ID was not found.'}), 404
    return jsonify({'success': True, 'location_id': location_id, 'lat': lat, 'lng': lng, 'location_verified': True})

@app.route('/api/locations')
@require_api_key
def list_locations():
    if not require_database():
        return jsonify({'error': 'MongoDB is unavailable', 'locations': []}), 503
    return jsonify({'locations': get_locations()})

@app.route('/api/alerts')
@require_api_key
def list_alerts():
    try:
        limit = int(request.args.get('limit', 100))
        if not 1 <= limit <= 200:
            raise ValueError
    except (TypeError, ValueError):
        return jsonify({'error': 'limit must be an integer between 1 and 200.'}), 400
    status = request.args.get('status')
    if status and status not in {'New', 'Acknowledged', 'Resolved'}:
        return jsonify({'error': 'status must be New, Acknowledged, or Resolved.'}), 400
    risk_level = request.args.get('risk_level')
    if risk_level and risk_level.upper() not in {'LOW', 'MEDIUM', 'HIGH', 'CRITICAL'}:
        return jsonify({'error': 'risk_level must be LOW, MEDIUM, HIGH, or CRITICAL.'}), 400
    if not require_database():
        return jsonify({'error': 'MongoDB is unavailable', 'alerts': []}), 503
    try:
        alerts = get_alerts(limit=limit, status=status, risk_level=risk_level,
                            location_name=request.args.get('location'))
    except PyMongoError:
        app.logger.exception('Could not retrieve alerts from MongoDB')
        return jsonify({'error': 'Could not retrieve alerts from MongoDB.'}), 503
    return jsonify({'alerts': alerts})

@app.route('/api/alerts/<int:alert_id>/acknowledge', methods=['POST'])
@require_api_key
@require_operator
def ack_alert(alert_id):
    if not require_database():
        return jsonify({'error': 'MongoDB is unavailable'}), 503
    changed = acknowledge_alert(alert_id)
    return jsonify({'success': bool(changed), 'message': 'Alert acknowledged.' if changed else 'Alert was already acknowledged, resolved, or not found.'})

@app.route('/api/alerts/<int:alert_id>/resolve', methods=['POST'])
@require_api_key
@require_operator
def resolve_alert_endpoint(alert_id):
    if not require_database():
        return jsonify({'error': 'MongoDB is unavailable'}), 503
    changed = resolve_alert(alert_id)
    return jsonify({'success': bool(changed), 'message': 'Alert resolved.' if changed else 'Alert is already resolved or was not found.'})

@app.route('/api/history')
@require_api_key
def list_history():
    if not require_database():
        return jsonify({'error': 'MongoDB is unavailable', 'sessions': []}), 503
    sessions = get_all_sessions(limit=40)
    return jsonify({'sessions': sessions})

@app.route('/api/traffic/history')
@require_api_key
def traffic_history_endpoint():
    if not require_database():
        return jsonify({'error': 'MongoDB is unavailable'}), 503
    try:
        result = get_traffic_history(
            page=request.args.get('page', 1), page_size=request.args.get('page_size', 50),
            location_name=request.args.get('location'), risk_level=request.args.get('risk_level'),
            start=request.args.get('start'), end=request.args.get('end'))
        return jsonify(result)
    except (ValueError, TypeError) as exc:
        return jsonify({'error': f'Invalid history filter: {exc}'}), 400

@app.route('/api/analytics/summary')
@require_api_key
def analytics_summary_endpoint():
    if not require_database():
        return jsonify({'error': 'MongoDB is unavailable'}), 503
    try:
        return jsonify(get_analytics_summary(request.args.get('days', 7)))
    except (ValueError, TypeError) as exc:
        return jsonify({'error': f'Invalid analytics range: {exc}'}), 400

@app.route('/api/routes/history')
@require_api_key
def route_history_endpoint():
    if not require_database():
        return jsonify({'error': 'MongoDB is unavailable'}), 503
    return jsonify({'items': get_route_history(limit=request.args.get('limit', 50))})

@app.route('/api/history/<session_id>')
@require_api_key
def session_details(session_id):
    if not require_database():
        return jsonify({'error': 'MongoDB is unavailable'}), 503
    summary = get_session_summary(session_id)
    if not summary:
        return jsonify({'error': 'Session not found'}), 404
    snapshots = get_session_snapshots(session_id, limit=60)
    return jsonify({
        'summary': summary,
        'snapshots': snapshots
    })

@app.route('/api/export/<session_id>')
@require_api_key
def export_session(session_id):
    """Export session telemetry as CSV."""
    if not require_database():
        return jsonify({'error': 'MongoDB is unavailable'}), 503
    snapshots = get_session_snapshots(session_id, limit=500)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        'Session ID', 'Frame Number', 'Timestamp', 'Vehicle Count',
        'Cars', 'Motorcycles', 'Buses', 'Trucks', 'Bicycles', 'Traffic Density',
        'Density Score', 'Avg Speed (km/h)', 'Visibility Score',
        'Weather Condition', 'Road Condition', 'Accident Risk Score (%)',
        'Accident Risk Level', 'Location'
    ])
    for s in snapshots:
        writer.writerow([
            s['session_id'], s['frame_number'], s['timestamp'], s['vehicle_count'],
            s['cars_count'], s['bikes_count'], s['buses_count'], s['trucks_count'], s.get('bicycles_count', 0),
            s['traffic_density'], s['density_score'], s['avg_speed_kmh'],
            s['visibility_score'], s['weather_condition'], s['road_condition'],
            s['accident_risk_score'], s['accident_risk_level'], s['location_name']
        ])
    output.seek(0)
    return send_file(
        io.BytesIO(output.getvalue().encode('utf-8')),
        mimetype='text/csv',
        as_attachment=True,
        download_name=f"traffic_analysis_{session_id}.csv"
    )

# ==========================================
# Phase 3 & Phase 5: Route Optimization & Smart Signals
# ==========================================

@app.route('/api/routes/network')
@require_api_key
def get_routes_network():
    """Return road network corridors with live risk and congestion overlays."""
    return jsonify(route_optimizer.get_network_topology())

@app.route('/api/geocode', methods=['POST'])
@require_api_key
def geocode_endpoint():
    data = request.get_json(silent=True) or {}
    query = str(data.get('query', '')).strip()
    if not query or len(query) > 300:
        return jsonify({'error': 'Enter a location between 1 and 300 characters.'}), 400
    try:
        candidates = route_optimizer.geocode_candidates(query)
        return jsonify({'candidates': candidates, 'count': len(candidates)})
    except ValueError as exc:
        return jsonify({'error': str(exc)}), 422

@app.route('/api/routes/optimize', methods=['POST'])
@require_api_key
def optimize_route_endpoint():
    """Compare only actual OSRM routes; missing live inputs remain unavailable."""
    data = request.get_json(silent=True) or {}
    origin = str(data.get('origin') or data.get('origin_id') or '').strip()
    destination = str(data.get('destination') or data.get('destination_id') or '').strip()
    if not origin or not destination or len(origin) > 300 or len(destination) > 300:
        return jsonify({'error': 'Provide a valid origin and destination (maximum 300 characters each).'}), 400
    result = route_optimizer.predict_between_exact_locations(
        origin_input=origin, destination_input=destination,
        origin_selected=data.get('origin_selected'), destination_selected=data.get('destination_selected'))
    if not result.get('error') and not result.get('needs_selection') and require_database():
        try:
            record_route_search(origin, destination, result)
        except Exception as exc:
            app.logger.warning('Could not save route history: %s', exc)
    return jsonify(result), (422 if result.get('error') else 200)

@app.route('/api/congestion/forecast')
@require_api_key
def get_congestion_forecast():
    """Predict traffic density and queue delays for +15m, +30m, +60m."""
    status = pipeline.get_status()
    if not status.get('is_running'):
        return jsonify({'available': False, 'horizons': [], 'message': 'Start a video monitoring session to calculate a prototype trend estimate.'})
    density_score = float(status.get('density_score', 0) or 0)
    vehicle_count = int(status.get('counts', {}).get('total_in_frame', 0) or 0)
    weather = status.get('weather', 'Clear')
    forecast = congestion_signal_engine.predict_congestion_horizons(density_score, vehicle_count, weather)
    return jsonify({'available': True, 'forecast_type': 'heuristic prototype estimate', 'horizons': forecast,
                    'current_density': density_score, 'weather': weather,
                    'message': 'Heuristic estimate from current video metrics; not a trained or live city-wide forecast.'})

@app.route('/api/signals/status')
@require_api_key
def get_signals_status():
    """Return adaptive traffic signal states and AI optimization recommendations."""
    status = pipeline.get_status()
    if not status.get('is_running'):
        return jsonify({'available': False, 'signals': [], 'message': 'Start a video session to populate the signal-timing simulation.'})
    density_level = status.get('density_level', 'Low')
    vehicle_count = int(status.get('counts', {}).get('total_in_frame', 0) or 0)
    signals = congestion_signal_engine.get_signal_telemetry(density_level, vehicle_count)
    return jsonify({'available': True, 'simulation_only': True, 'signals': signals,
                    'message': 'Signal phases are simulated in software; no physical traffic controller is connected.'})

@app.route('/api/signals/adjust', methods=['POST'])
@require_api_key
@require_operator
def adjust_signal_endpoint():
    """Manual or automated signal timing adjustment."""
    data = request.get_json() or {}
    junction_id = str(data.get('junction_id', DEFAULT_LOCATION_ID))
    try:
        green_sec = int(data.get('green_sec', 45))
        if not 5 <= green_sec <= 120:
            raise ValueError
    except (TypeError, ValueError):
        return jsonify({'error': 'green_sec must be an integer between 5 and 120.'}), 400
    forced_state = data.get('state')
    if forced_state is not None and forced_state not in {'GREEN', 'YELLOW', 'RED'}:
        return jsonify({'error': 'state must be GREEN, YELLOW or RED.'}), 400
    res = congestion_signal_engine.manually_adjust_signal(junction_id, green_sec, forced_state)
    return (jsonify(res), 404) if res.get('error') else jsonify(res)

@app.route('/api/security/status')
def security_status():
    """Return Phase 5 API security status."""
    return jsonify(get_security_status())

@app.errorhandler(413)
def upload_too_large(_error):
    return jsonify({'error': 'Video exceeds the 250 MB upload limit.'}), 413

@app.errorhandler(500)
def internal_error(_error):
    app.logger.exception('Unhandled application error')
    return jsonify({'error': 'An internal server error occurred. Check the application log.'}), 500

if __name__ == '__main__':
    # Auto-start a bundled sample only when MongoDB is ready; otherwise keep
    # the dashboard online and report the missing dependency to the operator.
    default_sample = os.path.join(SAMPLE_DIR, 'traffic_sample_highway.mp4')
    if DB_READY and os.path.exists(default_sample):
        init_ses_id = f'SES-INIT-{uuid.uuid4().hex[:8].upper()}'
        create_session(init_ses_id, 'traffic_sample_highway.mp4', default_sample,
                       location_id=None, location_name='Unassigned benchmark video')
        try:
            pipeline.start(video_path=default_sample, session_id=init_ses_id,
                location_id=None, location_name='Unassigned benchmark video',
                weather='Clear', road_cond='Normal', visibility='Auto')
        except ValueError as exc:
            print(f'Could not auto-start sample video: {exc}')
    elif not DB_READY:
        print('MongoDB is unavailable. Dashboard will start, but persistence/video sessions need MongoDB.')
    print('AI Traffic Monitoring Server starting on http://127.0.0.1:5000 ...')
    app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)
