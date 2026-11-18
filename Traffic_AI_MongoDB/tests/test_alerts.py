from alert_engine import classify_traffic_severity, alarm_kind


def test_low_risk_does_not_raise_alarm():
    assert classify_traffic_severity(25, 'Low') is None
    assert alarm_kind(None) == 'none'


def test_medium_is_visual_only():
    assert classify_traffic_severity(55, 'Medium') == 'MEDIUM'
    assert alarm_kind('MEDIUM') == 'visual_warning'


def test_high_density_triggers_high_alarm():
    assert classify_traffic_severity(45, 'High') == 'HIGH'
    assert alarm_kind('HIGH') == 'short_tone'


def test_critical_score_triggers_repeating_siren():
    assert classify_traffic_severity(86, 'Medium') == 'CRITICAL'
    assert alarm_kind('CRITICAL') == 'repeating_siren'


def test_high_density_and_high_risk_escalates_to_critical():
    assert classify_traffic_severity(72, 'High') == 'CRITICAL'
