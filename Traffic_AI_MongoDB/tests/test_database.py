import uuid
import pytest
pytest.importorskip('pymongo')
import database


def test_legacy_location_labels_are_sanitized_for_display():
    assert database._display_location_name('Northbound Highway 101 - Interchange 4B') == \
        'Legacy historical location (unverified)'
    assert database._display_location_name('HITEC City Main Road') == \
        'HITEC City (historical label; unverified)'


def _db_or_skip():
    try:
        database.init_db()
        return database.get_db()
    except Exception as exc:
        pytest.skip(f'MongoDB integration test requires a running server: {exc}')


def test_alert_duplicate_suppression_escalation_and_lifecycle():
    db = _db_or_skip()
    session_id = 'TEST-' + uuid.uuid4().hex
    first = database.record_alert(session_id, 'Test location', 'TRAFFIC_RISK', 72, 'HIGH', 'High risk', 'Review')
    duplicate = database.record_alert(session_id, 'Test location', 'TRAFFIC_RISK', 74, 'HIGH', 'Still high', 'Review')
    assert first == duplicate
    assert database.acknowledge_alert(first) is True
    # A higher severity reopens the incident and resets acknowledgement.
    escalated = database.record_alert(session_id, 'Test location', 'TRAFFIC_RISK', 91, 'CRITICAL', 'Critical', 'Act')
    assert escalated == first
    row = db.alerts.find_one({'_id': first})
    assert row['status'] == 'New'
    assert row['risk_level'] == 'CRITICAL'
    assert database.resolve_alert(first) is True
    assert db.alerts.find_one({'_id': first})['status'] == 'Resolved'
    db.alerts.delete_one({'_id': first})


def test_snapshot_writes_history_and_detection_summaries():
    db = _db_or_skip()
    session_id = 'TEST-' + uuid.uuid4().hex
    database.create_session(session_id, 'sample.mp4', 'sample.mp4')
    database.record_snapshot(session_id, 1, 3, 1, 1, 0, 1, 'Medium', 48, 35, 80,
                             'Clear', 'Normal', 42, 'Medium Risk', 'Test camera', 'HYD-01', bicycles=0)
    assert db.analysis_snapshots.count_documents({'session_id': session_id}) == 1
    assert db.traffic_readings.count_documents({'session_id': session_id}) == 1
    assert db.vehicle_detections.count_documents({'session_id': session_id}) == 1
    db.sessions.delete_one({'_id': session_id})
    db.analysis_snapshots.delete_many({'session_id': session_id})
    db.traffic_readings.delete_many({'session_id': session_id})
    db.vehicle_detections.delete_many({'session_id': session_id})
