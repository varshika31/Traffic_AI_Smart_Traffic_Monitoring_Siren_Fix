"""Pure traffic alert severity rules shared by runtime and unit tests."""

def classify_traffic_severity(risk_score, density_level):
    score = float(risk_score or 0.0)
    density = str(density_level or 'Unknown').strip().lower()
    if score >= 85.0 or (density == 'high' and score >= 70.0):
        return 'CRITICAL'
    if score >= 70.0 or density == 'high':
        return 'HIGH'
    if score >= 40.0:
        return 'MEDIUM'
    return None


def alarm_kind(severity):
    """Return visual/audio behaviour; sound is still gated by browser opt-in."""
    if severity == 'CRITICAL':
        return 'repeating_siren'
    if severity == 'HIGH':
        return 'short_tone'
    if severity == 'MEDIUM':
        return 'visual_warning'
    return 'none'
