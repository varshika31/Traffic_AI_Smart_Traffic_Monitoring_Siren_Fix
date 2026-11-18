# Phase 1 — Requirement Analysis

## System purpose
A software prototype that analyses uploaded/sample traffic video, displays vehicle and traffic indicators, calculates an explainable heuristic traffic-risk index, records operator alerts, and provides global road-route comparisons.

## User roles
- **Traffic operator:** monitors video, reviews risk indicators, acknowledges/resolves alerts, searches routes, and exports session data.
- **Administrator:** configures API keys and verified camera GPS coordinates; can create operator/viewer accounts through the admin API.
- **System:** processes video, stores readings, computes prototype indicators, and sends dashboard notifications.

The browser dashboard is a local demonstration interface. It does not implement a complete production-grade identity and permission-management console.

## Functional requirements and acceptance criteria
| ID | Requirement | Acceptance evidence |
|---|---|---|
| FR-01 | Load supported sample video | Video opens; invalid video returns a clear HTTP 400 error |
| FR-02 | Upload supported video | Allowed extension and size limit are enforced; unsafe path names are discarded |
| FR-03 | Detect supported vehicle classes | YOLO/OpenCV frame results show supported classes; zero detections are handled |
| FR-04 | Track vehicles and estimate density | Frame counts, tracker IDs, and occupancy-based density are displayed and stored |
| FR-05 | Estimate traffic risk | Risk score, input factors, warnings and limitations are displayed; it is not called a calibrated probability |
| FR-06 | Generate operator alerts | Medium/high/critical thresholds create MongoDB records; duplicate incidents are suppressed and severity escalation reopens an alert |
| FR-07 | Operate siren | Browser sound starts only after user enables it; high is a short tone; critical repeats until acknowledged/muted |
| FR-08 | Manage alert lifecycle | New → Acknowledged → Resolved; timestamps are stored and visible |
| FR-09 | Search routes globally | Address, city, station, landmark or coordinates are geocoded; ambiguous matches require selection |
| FR-10 | Compare actual routes | Only OSRM-returned geometry is drawn; one-route and no-route responses are handled |
| FR-11 | Persist monitoring data | Sessions, snapshots, traffic readings and detection summaries persist in MongoDB |
| FR-12 | View history/analytics | Date, location and risk filters; pagination; hourly aggregates; CSV export |

## Non-functional requirements
- Python/Flask modular backend; existing HTML/CSS/JavaScript dashboard retained.
- MongoDB persistence with indexes and UTC timestamps.
- No credentials committed to source control.
- Input validation, file size/extension checks, API-key checks for remote protected endpoints, and request throttling.
- Clear failure messages for MongoDB and external geocoding/routing outages.
- Browser audio must respect autoplay restrictions and explicit user choice.

## System limitations
- YOLO detects objects; it does not detect collisions by itself.
- Speed is approximate and depends on camera geometry/calibration. When no track speed exists, the UI shows N/A; a neutral internal speed baseline is used for risk scoring and disclosed in warnings.
- The accident-risk score is a rule-based/synthetic-data prototype index, not a validated accident probability.
- No live traffic feed is connected. OSRM route duration is a road-network estimate, not live traffic ETA.
- No route-specific accident dataset is connected; route-specific safety risk is shown as unavailable.
- No verified camera GPS or accident-history dataset is included. Camera markers appear only after an administrator sets verified coordinates.
- Smart signal timings are a software simulation; no physical signal controller is connected.

## Use cases
1. Operator launches a sample/uploaded video and monitors YOLO detections.
2. System records readings and raises a traffic-risk alert when measured prototype thresholds are met.
3. Operator enables siren from a user gesture, acknowledges an alert, and resolves it after conditions clear.
4. Operator filters traffic history and exports a session CSV.
5. Operator searches two global locations, chooses correct geocoding candidates when ambiguous, and compares actual OSRM routes.
6. Administrator creates a role account or configures verified camera coordinates using an admin API key.

## Traceability
See [`REQUIREMENTS_TRACEABILITY.md`](REQUIREMENTS_TRACEABILITY.md) for requirement → code → test mapping.
