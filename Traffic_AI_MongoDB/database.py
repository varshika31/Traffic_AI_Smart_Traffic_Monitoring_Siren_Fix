"""MongoDB persistence layer for the Smart Traffic project.
Collections: users, road_locations, sessions, analysis_snapshots, traffic_readings, vehicle_detections, alerts, route_history and counters.
MongoDB is the sole persistence backend.
"""
import os
from datetime import datetime, timezone, timedelta
import hashlib
import re
import math
from typing import Optional
from pymongo import MongoClient, DESCENDING, ASCENDING, ReturnDocument
from pymongo.errors import PyMongoError, ServerSelectionTimeoutError
from werkzeug.security import generate_password_hash, check_password_hash
from config import DEFAULT_LOCATIONS, DEFAULT_LOCATION_ID, LEGACY_LOCATION_IDS

MONGODB_URI = os.getenv('MONGODB_URI', 'mongodb://127.0.0.1:27017/?serverSelectionTimeoutMS=5000')
MONGODB_DATABASE = os.getenv('MONGODB_DATABASE', 'smart_traffic_db')
_client = None
_db = None


def get_db():
    global _client, _db
    if _db is None:
        _client = MongoClient(MONGODB_URI, serverSelectionTimeoutMS=5000, tz_aware=True)
        _client.admin.command('ping')
        _db = _client[MONGODB_DATABASE]
    return _db


def _now():
    return datetime.now(timezone.utc)



def _bounded_float(value, field, minimum, maximum):
    number = float(value)
    if not math.isfinite(number) or number < minimum or number > maximum:
        raise ValueError(f'{field} must be between {minimum} and {maximum}.')
    return number

def _next_id(name):
    result = get_db().counters.find_one_and_update(
        {'_id': name}, {'$inc': {'seq': 1}}, upsert=True,
        return_document=ReturnDocument.AFTER)
    return int(result['seq'])


def init_db():
    db = get_db()
    db.sessions.create_index([('created_at', DESCENDING)])
    db.analysis_snapshots.create_index([('session_id', ASCENDING), ('frame_number', ASCENDING)])
    db.alerts.create_index([('timestamp', DESCENDING)])
    db.alerts.create_index([('fingerprint', ASCENDING), ('timestamp', DESCENDING)])
    db.alerts.create_index([('status', ASCENDING), ('timestamp', DESCENDING)])
    db.analysis_snapshots.create_index([('timestamp', DESCENDING)])
    db.analysis_snapshots.create_index([('location_name', ASCENDING), ('timestamp', DESCENDING)])
    db.traffic_readings.create_index([('location_id', ASCENDING), ('timestamp', DESCENDING)])
    db.route_history.create_index([('created_at', DESCENDING)])
    db.vehicle_detections.create_index([('session_id', ASCENDING), ('timestamp', DESCENDING)])
    db.users.create_index([('username', ASCENDING)], unique=True)
    # Keep historical slot documents for session lookups, but remove their
    # unverified placeholders from active location selection.
    db.road_locations.update_many(
        {'_id': {'$in': list(LEGACY_LOCATION_IDS)}, 'location_verified': {'$ne': True}},
        {'$set': {'is_active': False, 'location_kind': 'legacy'}}
    )
    for loc in DEFAULT_LOCATIONS:
        existing = db.road_locations.find_one({'_id': loc['id']})
        location_fields = {
            'name': loc['name'], 'junction_lat': loc['junction_lat'],
            'junction_lng': loc['junction_lng'],
            'junction_reference_kind': loc['junction_reference_kind'],
            'junction_osm_type': loc['junction_osm_type'],
            'junction_osm_id': loc['junction_osm_id'],
            'junction_coordinate_source': loc['junction_coordinate_source'],
            'speed_limit': None, 'accident_history': None,
            'location_verified': False, 'is_active': True, 'location_kind': 'configured_junction'
        }
        if existing is None:
            db.road_locations.insert_one(dict({
                '_id': loc['id'], 'lat': None, 'lng': None,
                'current_risk_level': 'LOW', 'current_risk_score': 0.0,
                'current_density': 'Unknown'
            }, **location_fields))
        elif not existing.get('location_verified', False):
            db.road_locations.update_one({'_id': loc['id']}, {'$set': dict({
                'lat': None, 'lng': None
            }, **location_fields)})
        else:
            db.road_locations.update_one({'_id': loc['id']}, {'$set': {
                'junction_lat': loc['junction_lat'], 'junction_lng': loc['junction_lng'],
                'junction_reference_kind': loc['junction_reference_kind'],
                'junction_osm_type': loc['junction_osm_type'],
                'junction_osm_id': loc['junction_osm_id'],
                'junction_coordinate_source': loc['junction_coordinate_source'],
                'is_active': True, 'location_kind': 'configured_junction'
            }})

def create_session(session_id, video_name, video_path, total_frames=0, location_id: Optional[str] = DEFAULT_LOCATION_ID, location_name=None):
    session_fields = {
        'video_name': video_name, 'video_path': video_path, 'created_at': _now(),
        'status': 'processing', 'total_frames': total_frames, 'processed_frames': 0,
        'avg_density': 'Low', 'max_risk_score': 0.0, 'total_vehicles_detected': 0,
        'location_id': location_id
    }
    if location_name is not None:
        session_fields['location_name'] = str(location_name)
    get_db().sessions.update_one({'_id': session_id}, {'$set': session_fields}, upsert=True)


def update_session(session_id, processed_frames, avg_density=None, max_risk_score=None, total_vehicles=None, status=None):
    values = {'processed_frames': processed_frames}
    if avg_density is not None: values['avg_density'] = avg_density
    if total_vehicles is not None: values['total_vehicles_detected'] = total_vehicles
    if status is not None: values['status'] = status
    update = {'$set': values}
    if max_risk_score is not None: update['$max'] = {'max_risk_score': float(max_risk_score)}
    get_db().sessions.update_one({'_id': session_id}, update)


def record_snapshot(session_id, frame_number, vehicle_count, cars, bikes, buses, trucks,
                    density, density_score, avg_speed, visibility, weather, road_cond,
                    risk_score, risk_level, location_name='', location_id=None, bicycles=0):
    db = get_db(); timestamp = _now()
    if not session_id or int(frame_number) < 0:
        raise ValueError('session_id and a non-negative frame_number are required.')
    counts = [int(vehicle_count), int(cars), int(bikes), int(buses), int(trucks), int(bicycles)]
    if any(value < 0 for value in counts):
        raise ValueError('Vehicle counts cannot be negative.')
    density_value = _bounded_float(density_score, 'density_score', 0, 100)
    speed_value = _bounded_float(avg_speed, 'avg_speed_kmh', 0, 250)
    visibility_value = _bounded_float(visibility, 'visibility_score', 0, 100)
    risk_value = _bounded_float(risk_score, 'risk_score', 0, 100)
    snapshot = {
        'session_id': session_id, 'timestamp': timestamp, 'frame_number': int(frame_number),
        'vehicle_count': counts[0], 'cars_count': counts[1], 'bikes_count': counts[2],
        'buses_count': counts[3], 'trucks_count': counts[4], 'bicycles_count': counts[5], 'traffic_density': str(density),
        'density_score': density_value, 'avg_speed_kmh': speed_value,
        'visibility_score': visibility_value, 'weather_condition': str(weather),
        'road_condition': str(road_cond), 'accident_risk_score': risk_value,
        'accident_risk_level': str(risk_level), 'location_name': str(location_name),
        'location_id': location_id, 'source': 'video'
    }
    db.analysis_snapshots.insert_one(snapshot)
    # Time-series reading and detection summary collections support independent analytics.
    db.traffic_readings.insert_one({
        'session_id': session_id, 'location_id': location_id, 'location_name': str(location_name),
        'timestamp': timestamp, 'vehicle_count': int(vehicle_count), 'density': str(density),
        'density_score': density_value, 'average_speed_kmh': speed_value,
        'risk_score': risk_value, 'risk_level': str(risk_level), 'source': 'video'
    })
    db.vehicle_detections.insert_one({
        'session_id': session_id, 'location_id': location_id, 'timestamp': timestamp,
        'frame_number': int(frame_number), 'counts_by_class': {
            'car': int(cars), 'motorcycle': int(bikes), 'bus': int(buses), 'truck': int(trucks), 'bicycle': int(bicycles)
        }, 'total_in_frame': int(vehicle_count), 'source': 'video', 'aggregation': 'frame_summary'
    })


def record_alert(session_id, location_name, alert_type, risk_score, risk_level, message, recommended_action):
    """Create/reuse an ongoing alert; severity escalation updates the same incident."""
    db = get_db(); now = _now()
    level = str(risk_level or 'MEDIUM').upper()
    fingerprint_src = f"{session_id}|{location_name}|{alert_type}"
    fingerprint = hashlib.sha256(fingerprint_src.encode('utf-8')).hexdigest()
    existing = db.alerts.find_one({
        'fingerprint': fingerprint,
        'status': {'$in': ['New', 'Acknowledged']},
        'timestamp': {'$gte': now - timedelta(minutes=3)}
    }, sort=[('timestamp', DESCENDING)])
    if existing:
        order = {'LOW': 0, 'MEDIUM': 1, 'HIGH': 2, 'CRITICAL': 3}
        old_level = str(existing.get('risk_level', 'LOW')).upper()
        if order.get(level, 0) > order.get(old_level, 0):
            db.alerts.update_one({'_id': existing['_id']}, {'$set': {
                'risk_level': level, 'risk_score': float(risk_score), 'message': message,
                'recommended_action': recommended_action, 'updated_at': now,
                'severity_escalated_at': now, 'status': 'New', 'acknowledged_at': None
            }})
        else:
            db.alerts.update_one({'_id': existing['_id']}, {'$set': {'last_seen_at': now}})
        return int(existing['_id'])
    alert_id = _next_id('alert_id')
    db.alerts.insert_one({
        '_id': alert_id, 'alert_id': alert_id, 'fingerprint': fingerprint,
        'timestamp': now, 'last_seen_at': now, 'session_id': session_id,
        'location_name': str(location_name), 'alert_type': str(alert_type),
        'risk_score': float(risk_score), 'risk_level': level,
        'message': str(message), 'recommended_action': str(recommended_action),
        'status': 'New', 'acknowledged_at': None, 'resolved_at': None
    })
    return alert_id


def resolve_active_alerts(session_id=None, location_name=None):
    """Resolve alerts for a monitoring stream after the trigger condition clears."""
    query = {'status': {'$in': ['New', 'Acknowledged']}}
    if session_id:
        query['session_id'] = session_id
    if location_name:
        query['location_name'] = location_name
    return get_db().alerts.update_many(query, {'$set': {'status': 'Resolved', 'resolved_at': _now()}}).modified_count



def create_user(username, password, role='operator'):
    username = str(username or '').strip()
    if len(username) < 3 or len(username) > 80:
        raise ValueError('Username must contain 3 to 80 characters.')
    if not password or len(password) < 10 or len(password) > 1024:
        raise ValueError('Password must contain 10 to 1024 characters.')
    if role not in ('admin', 'operator', 'viewer'):
        raise ValueError('Role must be admin, operator, or viewer.')
    db = get_db()
    if db.users.find_one({'username': username}):
        raise ValueError('That username already exists.')
    db.users.insert_one({'username': username, 'password_hash': generate_password_hash(password),
                         'role': role, 'active': True, 'created_at': _now()})
    return username


def authenticate_user(username, password):
    user = get_db().users.find_one({'username': str(username or '').strip(), 'active': True})
    if not user or not check_password_hash(user.get('password_hash', ''), password or ''):
        return None
    return {'username': user['username'], 'role': user.get('role', 'viewer')}

def _public(doc):
    if not doc: return None
    result = dict(doc)
    mongo_id = result.pop('_id', None)
    if 'session_id' not in result and isinstance(mongo_id, str): result['session_id'] = mongo_id
    if 'id' not in result and isinstance(mongo_id, int): result['id'] = mongo_id
    if 'location_name' in result:
        result['location_name'] = _display_location_name(result['location_name'])
    return result


def _display_location_name(name):
    value = str(name or '')
    if re.search(r'\b(?:highway|interchange)\b', value, re.IGNORECASE):
        return 'Legacy historical location (unverified)'
    if value.strip().casefold() == 'hitec city main road':
        return 'HITEC City (historical label; unverified)'
    return value


def get_alerts(limit=25, status=None, risk_level=None, location_name=None):
    query = {}
    if status: query['status'] = status
    if risk_level: query['risk_level'] = str(risk_level).upper()
    if location_name: query['location_name'] = {'$regex': re.escape(str(location_name)[:120]), '$options': 'i'}
    limit = max(1, min(int(limit), 200))
    return [_public(x) for x in get_db().alerts.find(query).sort('timestamp', DESCENDING).limit(limit)]


def acknowledge_alert(alert_id):
    try: alert_id = int(alert_id)
    except (TypeError, ValueError): return False
    result = get_db().alerts.update_one({'_id': alert_id, 'status': 'New'}, {'$set': {'status': 'Acknowledged', 'acknowledged_at': _now()}})
    return result.modified_count > 0


def resolve_alert(alert_id):
    try: alert_id = int(alert_id)
    except (TypeError, ValueError): return False
    result = get_db().alerts.update_one({'_id': alert_id, 'status': {'$in': ['New', 'Acknowledged']}}, {'$set': {'status': 'Resolved', 'resolved_at': _now()}})
    return result.modified_count > 0


def record_route_search(origin, destination, result):
    route_summaries = [{
        'route_number': route.get('route_number'), 'route_label': route.get('route_label'),
        'distance_km': route.get('distance_km'), 'travel_time_min': route.get('travel_time_min'),
        'balanced_score': route.get('balanced_score'), 'is_recommended': bool(route.get('is_recommended'))
    } for route in result.get('routes', [])]
    get_db().route_history.insert_one({'origin': str(origin)[:300], 'destination': str(destination)[:300],
        'route_options': route_summaries, 'result_summary': {
            'route_count': len(route_summaries), 'recommended_route': result.get('balanced_route', {}).get('route_number'),
            'recommendation_basis': result.get('recommendation_basis')}, 'created_at': _now()})


def get_locations():
    rows=[]
    for doc in get_db().road_locations.find({'is_active': {'$ne': False}}).sort('_id', ASCENDING):
        doc['id'] = doc.pop('_id')
        rows.append(doc)
    return rows


def update_location_risk(loc_id, risk_score, risk_level, density):
    get_db().road_locations.update_one({'_id': loc_id}, {'$set': {
        'current_risk_score': float(risk_score), 'current_risk_level': risk_level,
        'current_density': density, 'updated_at': _now()}})



def update_location_coordinates(loc_id, name, lat, lng):
    result = get_db().road_locations.update_one({'_id': loc_id}, {'$set': {
        'name': str(name), 'lat': float(lat), 'lng': float(lng), 'location_verified': True,
        'coordinates_updated_at': _now()
    }})
    return result.modified_count > 0 or get_db().road_locations.find_one({'_id': loc_id}) is not None

def get_all_sessions(limit=50):
    db=get_db(); rows=[]
    for s in db.sessions.find().sort('created_at', DESCENDING).limit(int(limit)):
        s['session_id']=s.pop('_id')
        s.pop('video_path', None)
        loc=db.road_locations.find_one({'_id': s.get('location_id')}, {'name':1, 'is_active':1})
        if loc and loc.get('is_active') is False:
            s['location_name'] = 'Legacy monitoring location (unverified)'
        else:
            s['location_name'] = _display_location_name(
                (loc or {}).get('name') or s.get('location_name', '')
            )
        rows.append(s)
    return rows


def get_session_snapshots(session_id, limit=100):
    rows=[]
    for d in get_db().analysis_snapshots.find({'session_id': session_id}).sort('frame_number', ASCENDING).limit(int(limit)):
        d.pop('_id', None)
        d['location_name'] = _display_location_name(d.get('location_name'))
        rows.append(d)
    return rows



def get_traffic_history(page=1, page_size=50, location_name=None, risk_level=None, start=None, end=None):
    page = max(1, int(page)); page_size = max(1, min(int(page_size), 200))
    query = {}
    if location_name:
        query['location_name'] = {'$regex': re.escape(str(location_name)[:120]), '$options': 'i'}
    if risk_level:
        query['accident_risk_level'] = str(risk_level)
    time_query = {}
    if start:
        time_query['$gte'] = datetime.fromisoformat(start.replace('Z', '+00:00'))
    if end:
        time_query['$lte'] = datetime.fromisoformat(end.replace('Z', '+00:00'))
    if time_query:
        query['timestamp'] = time_query
    collection = get_db().analysis_snapshots
    total = collection.count_documents(query)
    rows = []
    cursor = collection.find(query).sort('timestamp', DESCENDING).skip((page - 1) * page_size).limit(page_size)
    for doc in cursor:
        doc.pop('_id', None)
        doc['location_name'] = _display_location_name(doc.get('location_name'))
        rows.append(doc)
    return {'items': rows, 'total': total, 'page': page, 'page_size': page_size}



def get_analytics_summary(days=7):
    days = max(1, min(int(days), 90))
    cutoff = _now() - timedelta(days=days)
    docs = list(get_db().analysis_snapshots.find({'timestamp': {'$gte': cutoff}}).sort('timestamp', ASCENDING).limit(20000))
    hourly = [0] * 24
    daily = {}
    density_totals = {'Low': 0, 'Medium': 0, 'High': 0, 'Other': 0}
    risk_totals = {'Low Risk': 0, 'Medium Risk': 0, 'High Risk': 0, 'Critical Risk': 0, 'Other': 0}
    vehicle_totals = {'cars': 0, 'motorcycles': 0, 'bicycles': 0, 'buses': 0, 'trucks': 0}
    location_risk = {}
    for doc in docs:
        stamp = doc.get('timestamp')
        if stamp:
            count = int(doc.get('vehicle_count', 0) or 0)
            hourly[stamp.hour] += count
            day_key = stamp.date().isoformat()
            daily[day_key] = daily.get(day_key, 0) + count
        density = doc.get('traffic_density', 'Other')
        density_totals[density if density in density_totals else 'Other'] += 1
        risk = doc.get('accident_risk_level', 'Other')
        risk_totals[risk if risk in risk_totals else 'Other'] += 1
        vehicle_totals['cars'] += int(doc.get('cars_count', 0) or 0)
        vehicle_totals['motorcycles'] += int(doc.get('bikes_count', 0) or 0)
        vehicle_totals['bicycles'] += int(doc.get('bicycles_count', 0) or 0)
        vehicle_totals['buses'] += int(doc.get('buses_count', 0) or 0)
        vehicle_totals['trucks'] += int(doc.get('trucks_count', 0) or 0)
        name = _display_location_name(doc.get('location_name')) or 'Unspecified location'
        item = location_risk.setdefault(name, {'samples': 0, 'risk_sum': 0.0, 'risk_max': 0.0})
        score = float(doc.get('accident_risk_score', 0) or 0)
        item['samples'] += 1; item['risk_sum'] += score; item['risk_max'] = max(item['risk_max'], score)
    high_risk_locations = [{'location': name, 'average_risk_score': round(v['risk_sum']/v['samples'], 1),
                            'max_risk_score': round(v['risk_max'], 1), 'samples': v['samples']}
                           for name, v in location_risk.items()]
    high_risk_locations.sort(key=lambda x: x['average_risk_score'], reverse=True)
    return {'days': days, 'snapshot_count': len(docs), 'hourly_vehicle_counts_utc': hourly,
            'daily_vehicle_counts_utc': [{'date': key, 'vehicle_count': daily[key]} for key in sorted(daily)],
            'density_distribution': density_totals, 'risk_level_distribution': risk_totals,
            'vehicle_type_totals': vehicle_totals, 'high_risk_locations': high_risk_locations[:10],
            'accident_hotspots_available': False,
            'note': 'Aggregates are derived from recorded video snapshots. They are not population-wide traffic statistics or verified accident hotspots.'}

def get_route_history(limit=50):
    limit = max(1, min(int(limit), 200))
    rows = []
    for doc in get_db().route_history.find().sort('created_at', DESCENDING).limit(limit):
        doc.pop('_id', None); rows.append(doc)
    return rows

def get_session_summary(session_id):
    db=get_db(); session=db.sessions.find_one({'_id': session_id})
    if not session: return None
    session['session_id']=session.pop('_id')
    session.pop('video_path', None)
    if 'location_name' in session:
        session['location_name'] = _display_location_name(session['location_name'])
    docs=list(db.analysis_snapshots.find({'session_id': session_id}, {
        'vehicle_count':1, 'avg_speed_kmh':1, 'accident_risk_score':1,
        'cars_count':1, 'bikes_count':1, 'buses_count':1, 'trucks_count':1, 'bicycles_count':1}))
    def vals(k): return [float(d.get(k,0) or 0) for d in docs]
    def avg(k):
        v=vals(k); return sum(v)/len(v) if v else 0
    session['stats']={
        'avg_vehicles': avg('vehicle_count'), 'max_vehicles': max(vals('vehicle_count'), default=0),
        'avg_speed': avg('avg_speed_kmh'), 'max_speed': max(vals('avg_speed_kmh'), default=0),
        'avg_risk': avg('accident_risk_score'), 'max_risk': max(vals('accident_risk_score'), default=0),
        'total_cars_seen': sum(vals('cars_count')), 'total_bikes_seen': sum(vals('bikes_count')),
        'total_buses_seen': sum(vals('buses_count')), 'total_trucks_seen': sum(vals('trucks_count')), 'total_bicycles_seen': sum(vals('bicycles_count'))}
    return session
