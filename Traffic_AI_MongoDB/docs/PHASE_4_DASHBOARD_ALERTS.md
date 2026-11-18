# Phase 4 — Dashboard, Analytics and High-Risk Traffic Alarm

## Dashboard
The existing Flask/HTML/CSS/JavaScript dashboard remains the main interface. It shows video, detections, counts, density, approximate speed availability, a risk index, charts, history and route results.

## Alarm severity
- LOW: ordinary dashboard state; no alert siren.
- MEDIUM: visual/yellow warning and persisted alert history.
- HIGH: prominent red operator notification and one short browser tone if sound has been enabled.
- CRITICAL: prominent red notification and repeated browser siren until acknowledged or muted.

Severity is based on the prototype risk score and observed density thresholds in `alert_engine.py`. It is a warning, not proof of an accident. No collision alert is generated because a validated collision detector is not present.

## Operator controls
- Enable siren: explicit click creates/resumes Web Audio context, satisfying browser autoplay restrictions.
- Mute alarm: stops sound but leaves the visual notification and alert record visible. Unmuting resumes a still-active unacknowledged critical alarm.
- Acknowledge: stores `acknowledged_at` and stops repeating sound for that alert.
- Mark resolved: stores `resolved_at`. Active alerts are also automatically resolved when the monitoring condition falls below alert thresholds.
- Duplicate suppression: same ongoing incident is updated rather than repeatedly inserted. Escalation to a higher severity resets the alert to New.

## Analytics
The dashboard uses recorded snapshots for hourly vehicle counts, vehicle class totals, density/risk distributions and location-wise risk-index summaries. These are observations from videos processed by this installation, not city-wide traffic statistics. Accident hotspot maps remain unavailable until a verified historical accident dataset is supplied.
