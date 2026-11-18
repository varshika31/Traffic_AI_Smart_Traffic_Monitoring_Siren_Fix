import pytest
np = pytest.importorskip('numpy')
from accident_predictor import predictor


def test_rule_based_risk_is_bounded_and_explainable():
    result = predictor.predict_rule_based('High', 75, 'Obstructed', 'Heavy rain', 'Wet', 'Test location')
    assert 0 <= result['risk_score'] <= 100
    assert result['risk_level'] in {'LOW', 'MEDIUM', 'HIGH'}
    assert result['contributions']
    assert result['warnings']


def test_ml_demo_returns_explicit_model_metadata():
    result = predictor.predict_ml('Low', 40, 'Clear', 'Clear', 'Normal', 'Test location')
    assert 0 <= result['risk_score'] <= 100
    assert result['is_ml'] is True
    assert 'model_type' in result
