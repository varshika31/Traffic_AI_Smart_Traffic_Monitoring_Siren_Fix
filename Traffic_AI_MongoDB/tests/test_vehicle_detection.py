import pytest
pytest.importorskip('ultralytics')
from cv_engine import VehicleTracker


def test_tracker_assigns_and_reuses_vehicle_id():
    tracker = VehicleTracker()
    objects, _ = tracker.update([((10, 10, 30, 30), 'car')], fps=15)
    first_id = next(iter(objects))
    objects, _ = tracker.update([((12, 10, 32, 30), 'car')], fps=15)
    assert list(objects.keys()) == [first_id]
    assert tracker.total_unique_count == 1


def test_tracker_handles_zero_detections():
    tracker = VehicleTracker()
    tracker.update([], fps=15)
    assert tracker.total_unique_count == 0
    assert tracker.objects == {}
