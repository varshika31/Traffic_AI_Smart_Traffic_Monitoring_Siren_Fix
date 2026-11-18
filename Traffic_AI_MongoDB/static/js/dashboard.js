// Traffic AI Dashboard State & Real-Time Sync
let densityChart = null;
let vehicleBreakdownChart = null;
let speedTrendChart = null;
let hourlyTrafficChart = null;
let dailyTrafficChart = null;
let alarmAudioContext = null;
let alarmSoundEnabled = false;
let alarmMuted = false;
let criticalAlarmTimer = null;
const highWarningAlertIds = new Set();
let currentCriticalAlertId = null;
let currentUrgentAlertId = null;
let alertsRequestInFlight = false;
let trafficHistoryPage = 1;

const densityHistory = [];
const riskHistory = [];
const timeLabels = [];

document.addEventListener('DOMContentLoaded', () => {
    initTabNavigation();
    initVideoControls();
    initLiveEnvironmentControls();
    initCharts();
    loadMonitoringLocations();
    loadSampleVideosList();
    loadHistorySessions();
    loadTrafficHistory();
    loadRouteHistory();
    loadAnalyticsSummary();
    loadAlertsList();
    initDropZone();
    computeRouteOptimization();
    loadCorridorsTable();
    loadCongestionForecast();
    loadSignalsStatus();
    initTrafficAlarmControls();

    // Start polling live telemetry every 900ms
    setInterval(fetchLiveTelemetry, 900);
    // Periodically update alerts, history, signals, and forecasts
    setInterval(loadAlertsList, 5000);
    setInterval(loadAnalyticsSummary, 30000);
    setInterval(loadSignalsStatus, 1500);
    setInterval(loadCongestionForecast, 6000);
    setInterval(loadCorridorsTable, 6000);
});

async function loadMonitoringLocations() {
    const select = document.getElementById('monitor-location-select');
    const status = document.getElementById('monitor-location-status');
    if (!select) return;

    try {
        const response = await fetch('/api/locations');
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
        if (!Array.isArray(data.locations) || data.locations.length === 0) {
            throw new Error('No active monitoring locations are configured.');
        }

        select.replaceChildren();
        data.locations.forEach(location => {
            const option = document.createElement('option');
            option.value = location.id;
            option.textContent = `${location.name} — configured location (camera/feed not implied)`;
            select.appendChild(option);
        });
        select.disabled = false;
        if (status) {
            status.textContent = 'Sample videos are benchmark footage, not footage from these locations. Uploaded video will be associated with the selected location.';
        }
    } catch (error) {
        console.error('Failed to load configured monitoring locations:', error);
        select.replaceChildren(new Option('Locations unavailable', ''));
        select.disabled = true;
        if (status) status.textContent = `Unable to load locations: ${error.message}`;
    }
}

function getSelectedMonitoringLocationId() {
    return document.getElementById('monitor-location-select')?.value || '';
}

// Tab Navigation
function initTabNavigation() {
    const tabs = document.querySelectorAll('.nav-tab');
    tabs.forEach(tab => {
        tab.addEventListener('click', () => {
            const targetId = tab.getAttribute('data-target');
            document.querySelectorAll('.nav-tab').forEach(t => t.classList.remove('active'));
            document.querySelectorAll('.tab-pane').forEach(p => p.classList.remove('active'));

            tab.classList.add('active');
            const targetPane = document.getElementById(targetId);
            if (targetPane) {
                targetPane.classList.add('active');
            }

            if (targetId === 'pane-map' && window.trafficMap) {
                setTimeout(() => {
                    window.trafficMap.invalidateSize();
                    window.refreshRouteMap?.();
                }, 200);
            }

            if (targetId === 'pane-routing') {
                setTimeout(() => {
                    window.refreshRoutePreviewMap?.();
                }, 200);
            }
        });
    });

    document.getElementById('btn-show-route-map')?.addEventListener('click', () => {
        document.querySelector('.nav-tab[data-target="pane-map"]')?.click();
    });
}

// Fetch live telemetry from backend pipeline
async function fetchLiveTelemetry() {
    try {
        const res = await fetch('/api/current_stats');
        if (!res.ok) return;
        const data = await res.json();
        updateDashboardUI(data);
    } catch (err) {
        console.error("Telemetry sync error:", err);
    }
}

function updateDashboardUI(data) {
    if (!data) return;
    if (!data.is_running) {
        ['kpi-total-vehicles', 'kpi-unique-total', 'kpi-cars', 'kpi-bikes', 'kpi-buses', 'kpi-trucks'].forEach(id => {
            const el = document.getElementById(id); if (el) el.textContent = '0';
        });
        const density = document.getElementById('kpi-density'); if (density) { density.textContent = 'NO VIDEO'; density.className = 'kpi-value'; }
        const densityScore = document.getElementById('kpi-density-score'); if (densityScore) densityScore.textContent = 'Waiting for video input';
        const speed = document.getElementById('kpi-speed'); if (speed) speed.textContent = 'N/A';
        const gauge = document.getElementById('gauge-score-text'); if (gauge) gauge.textContent = '--';
        const badge = document.getElementById('risk-level-badge'); if (badge) { badge.textContent = 'NO DATA'; badge.className = 'risk-level-badge'; }
        const warning = document.getElementById('live-warning-content'); if (warning) warning.textContent = 'Start a video monitoring session to calculate traffic conditions.';
        const action = document.getElementById('live-recommendation-content'); if (action) action.textContent = 'Select a sample video or upload a supported traffic video.';
        return;
    }

    // 1. Vehicle Counts
    const counts = data.counts || {};
    document.getElementById('kpi-total-vehicles').textContent = counts.total_in_frame || 0;
    document.getElementById('kpi-cars').textContent = counts.car || 0;
    document.getElementById('kpi-bikes').textContent = counts.motorcycle || 0;
    document.getElementById('kpi-buses').textContent = counts.bus || 0;
    document.getElementById('kpi-trucks').textContent = counts.truck || 0;
    document.getElementById('kpi-unique-total').textContent = counts.unique_total || 0;

    // 2. Traffic Density
    const densityLevel = data.density_level || 'Low';
    const densityScore = data.density_score || 0;
    const densityElem = document.getElementById('kpi-density');
    densityElem.textContent = densityLevel.toUpperCase();
    densityElem.className = 'kpi-value ' + (densityLevel === 'High' ? 'text-red' : densityLevel === 'Medium' ? 'text-amber' : 'text-emerald');
    document.getElementById('kpi-density-score').textContent = `${densityScore}% road occupancy`;

    // 3. Avg Speed
    const avgSpeed = Number(data.avg_speed_kmh || 0);
    document.getElementById('kpi-speed').textContent = data.speed_estimate_available ? `${avgSpeed.toFixed(0)} km/h` : 'N/A';

    // 4. Visibility Score
    const visScore = data.visibility_score || 100;
    document.getElementById('kpi-visibility').textContent = `${visScore.toFixed(0)}%`;
    document.getElementById('kpi-visibility-label').textContent = visScore < 50 ? 'Obstructed' : visScore < 80 ? 'Moderate' : 'Clear';

    // 5. Accident Risk Meter & Gauge
    const risk = data.risk || { risk_score: 15, risk_level: 'LOW', badge_color: '#10b981' };
    const score = risk.risk_score || 0;
    const level = risk.risk_level || 'LOW';

    document.getElementById('gauge-score-text').textContent = `${score.toFixed(0)}%`;
    
    // SVG circular progress calculation
    // Circle circumference = 2 * PI * r = 2 * 3.14159 * 70 = 439.8
    const circumference = 440;
    const offset = circumference - (score / 100) * circumference;
    const gaugeFill = document.getElementById('gauge-fill-path');
    if (gaugeFill) {
        gaugeFill.style.strokeDashoffset = offset;
        gaugeFill.style.stroke = risk.badge_color || (score >= 70 ? '#ef4444' : score >= 40 ? '#f59e0b' : '#10b981');
    }

    const badgeElem = document.getElementById('risk-level-badge');
    badgeElem.textContent = `${level} ACCIDENT RISK`;
    badgeElem.className = 'risk-level-badge ' + (level === 'CRITICAL' || level === 'HIGH' ? 'risk-high' : level === 'MEDIUM' ? 'risk-medium' : 'risk-low');

    // 6. Contributing Factors Breakdown
    updateFactorBars(risk.contributions, score);

    // 7. Dynamic Warning & Suggested Preventive Actions
    const warningText = (risk.warnings && risk.warnings.length > 0) ? risk.warnings[0] : "Traffic flow is within normal safety thresholds.";
    document.getElementById('live-warning-content').textContent = warningText;

    const actionText = risk.suggested_action || "Maintain standard monitoring and speed enforcement.";
    document.getElementById('live-recommendation-content').textContent = actionText;

    // 8. Model Info Tag
    document.getElementById('live-model-tag').textContent = data.use_ml_model ? 'Trained ML Model' : 'Rule-Based Engine (Prototype)';

    // 9. Update Live Charts
    updateChartsTelemetry(densityScore, score, counts, avgSpeed, data.speed_estimate_available);
}

function updateFactorBars(contributions, totalRisk) {
    if (!contributions) return;

    const map = {
        'traffic_density': { fill: 'bar-fill-density', val: 'val-density' },
        'vehicle_speed': { fill: 'bar-fill-speed', val: 'val-speed' },
        'road_visibility': { fill: 'bar-fill-visibility', val: 'val-visibility' },
        'weather_condition': { fill: 'bar-fill-weather', val: 'val-weather' },
        'road_condition': { fill: 'bar-fill-road', val: 'val-road' }
    };

    for (const [key, ids] of Object.entries(map)) {
        if (contributions[key]) {
            const item = contributions[key];
            const fillElem = document.getElementById(ids.fill);
            const valElem = document.getElementById(ids.val);
            if (fillElem && valElem) {
                // normalized percentage representation
                const widthPct = Math.min(100, Math.max(8, item.risk_contribution * 2.5));
                fillElem.style.width = `${widthPct}%`;
                valElem.textContent = `${item.value} (+${item.risk_contribution}%)`;
            }
        }
    }
}

// Charts Initialization
function initCharts() {
    // 1. Density & Risk Line Chart
    const ctxDensity = document.getElementById('chart-density-timeline');
    if (ctxDensity) {
        densityChart = new Chart(ctxDensity, {
            type: 'line',
            data: {
                labels: timeLabels,
                datasets: [
                    {
                        label: 'Traffic Density (%)',
                        data: densityHistory,
                        borderColor: '#06b6d4',
                        backgroundColor: 'rgba(6, 182, 212, 0.1)',
                        tension: 0.35,
                        fill: true,
                        borderWidth: 2
                    },
                    {
                        label: 'Accident Risk (%)',
                        data: riskHistory,
                        borderColor: '#ef4444',
                        backgroundColor: 'rgba(239, 68, 68, 0.05)',
                        borderDash: [4, 4],
                        tension: 0.35,
                        borderWidth: 2
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { labels: { color: '#94a3b8', font: { size: 11 } } }
                },
                scales: {
                    x: { ticks: { color: '#64748b', maxTicksLimit: 8 }, grid: { color: 'rgba(255,255,255,0.04)' } },
                    y: { min: 0, max: 100, ticks: { color: '#64748b' }, grid: { color: 'rgba(255,255,255,0.04)' } }
                }
            }
        });
    }

    // 2. Vehicle Breakdown Doughnut Chart
    const ctxBreakdown = document.getElementById('chart-vehicle-breakdown');
    if (ctxBreakdown) {
        vehicleBreakdownChart = new Chart(ctxBreakdown, {
            type: 'doughnut',
            data: {
                labels: ['Cars', 'Trucks', 'Buses', 'Motorcycles', 'Bicycles'],
                datasets: [{
                    data: [0, 0, 0, 0, 0],
                    backgroundColor: ['#00d7ff', '#ff0080', '#00ff80', '#ff8000'],
                    borderColor: '#111827',
                    borderWidth: 2
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { position: 'bottom', labels: { color: '#cbd5e1', font: { size: 11 } } }
                },
                cutout: '68%'
            }
        });
    }

    const ctxHourly = document.getElementById('chart-hourly-traffic');
    if (ctxHourly) {
        hourlyTrafficChart = new Chart(ctxHourly, {
            type: 'bar',
            data: { labels: Array.from({length:24}, (_, hour) => `${String(hour).padStart(2,'0')}:00`),
                datasets: [{ label: 'Vehicles across recorded snapshots', data: Array(24).fill(0), borderRadius: 4 }] },
            options: { responsive: true, maintainAspectRatio: false,
                plugins: { legend: { labels: { color: '#94a3b8' } } },
                scales: { x: { ticks: { color: '#64748b', maxTicksLimit: 8 } }, y: { beginAtZero: true, ticks: { color: '#64748b' } } } }
        });
    }

    const ctxDaily = document.getElementById('chart-daily-traffic');
    if (ctxDaily) {
        dailyTrafficChart = new Chart(ctxDaily, {
            type: 'bar', data: { labels: [], datasets: [{ label: 'Vehicles across recorded snapshots', data: [], borderRadius: 4 }] },
            options: { responsive: true, maintainAspectRatio: false,
                plugins: { legend: { labels: { color: '#94a3b8' } } },
                scales: { x: { ticks: { color: '#64748b' } }, y: { beginAtZero: true, ticks: { color: '#64748b' } } } }
        });
    }

    // 3. Analytics Tab Speed Chart
    const ctxSpeed = document.getElementById('chart-speed-trends');
    if (ctxSpeed) {
        speedTrendChart = new Chart(ctxSpeed, {
            type: 'bar',
            data: {
                labels: ['Average estimated speed (km/h)'],
                datasets: [{
                    label: 'Approximate average speed (km/h)',
                    data: [0],
                    backgroundColor: ['#10b981', '#06b6d4', '#3b82f6', '#f59e0b', '#ef4444'],
                    borderRadius: 4
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { display: false } },
                scales: {
                    x: { ticks: { color: '#94a3b8', font: { size: 10 } }, grid: { display: false } },
                    y: { ticks: { color: '#64748b' }, grid: { color: 'rgba(255,255,255,0.05)' } }
                }
            }
        });
    }
}

async function loadAnalyticsSummary() {
    try {
        const response = await fetch('/api/analytics/summary?days=7');
        if (!response.ok) throw new Error(`Analytics API returned ${response.status}`);
        const data = await response.json();
        const note = document.getElementById('analytics-summary-note');
        if (note) note.textContent = `${data.snapshot_count || 0} recorded snapshots in the last ${data.days || 7} days. ${data.note || ''}`;
        if (hourlyTrafficChart) {
            hourlyTrafficChart.data.datasets[0].data = data.hourly_vehicle_counts_utc || Array(24).fill(0);
            hourlyTrafficChart.update('none');
        }
        if (dailyTrafficChart) {
            const daily = data.daily_vehicle_counts_utc || [];
            dailyTrafficChart.data.labels = daily.map(item => item.date);
            dailyTrafficChart.data.datasets[0].data = daily.map(item => item.vehicle_count);
            dailyTrafficChart.update('none');
        }
        const riskSummary = document.getElementById('analytics-risk-summary');
        if (riskSummary) {
            const dist = data.risk_level_distribution || {};
            const top = (data.high_risk_locations || []).slice(0, 3).map(item => `${item.location}: avg index ${item.average_risk_score}`).join(' · ');
            riskSummary.textContent = `Risk-level snapshots: ${Object.entries(dist).map(([key, value]) => `${key} ${value}`).join(' · ')}. Highest recorded risk-index locations: ${top || 'Not enough records'}. Verified accident hotspots: unavailable (no incident dataset connected).`;
        }
    } catch (error) {
        const note = document.getElementById('analytics-summary-note');
        if (note) note.textContent = `Historical analytics unavailable: ${error.message}`;
    }
}

function updateChartsTelemetry(densityScore, riskScore, counts, avgSpeed = 0, speedAvailable = false) {
    const now = new Date();
    const timeStr = now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });

    timeLabels.push(timeStr);
    densityHistory.push(densityScore);
    riskHistory.push(riskScore);

    if (timeLabels.length > 25) {
        timeLabels.shift();
        densityHistory.shift();
        riskHistory.shift();
    }

    if (densityChart) {
        densityChart.update('none');
    }

    if (speedTrendChart) {
        speedTrendChart.data.datasets[0].data = [speedAvailable ? avgSpeed : 0];
        speedTrendChart.update('none');
    }

    if (vehicleBreakdownChart && counts) {
        vehicleBreakdownChart.data.datasets[0].data = [
            counts.car || 0,
            counts.truck || 0,
            counts.bus || 0,
            counts.motorcycle || 0,
            counts.bicycle || 0
        ];
        vehicleBreakdownChart.update('none');
    }
}

// Video Controls
function initVideoControls() {
    document.getElementById('btn-pause-stream')?.addEventListener('click', async () => {
        await fetch('/api/process/pause', { method: 'POST' });
    });

    document.getElementById('btn-play-stream')?.addEventListener('click', async () => {
        await fetch('/api/process/resume', { method: 'POST' });
    });

    document.getElementById('btn-reset-stream')?.addEventListener('click', async () => {
        await fetch('/api/process/reset', { method: 'POST' });
    });
}

// Live Environment Controls (On-The-Fly updates)
function initLiveEnvironmentControls() {
    const weatherSelect = document.getElementById('live-weather-select');
    const roadSelect = document.getElementById('live-road-select');
    const visSelect = document.getElementById('live-vis-select');
    const mlToggle = document.getElementById('live-ml-toggle');

    const updateEnv = async () => {
        await fetch('/api/process/configure', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                weather: weatherSelect ? weatherSelect.value : 'Clear',
                road_condition: roadSelect ? roadSelect.value : 'Normal',
                visibility: visSelect ? visSelect.value : 'Auto',
                use_ml: mlToggle ? mlToggle.checked : false
            })
        });
    };

    if (weatherSelect) weatherSelect.addEventListener('change', updateEnv);
    if (roadSelect) roadSelect.addEventListener('change', updateEnv);
    if (visSelect) visSelect.addEventListener('change', updateEnv);
    if (mlToggle) mlToggle.addEventListener('change', updateEnv);
}

// Sample Video List Loader
async function loadSampleVideosList() {
    try {
        const res = await fetch('/api/samples');
        const data = await res.json();
        const container = document.getElementById('sample-videos-list');
        if (!container || !data.samples) return;

        container.innerHTML = '';
        data.samples.forEach(sample => {
            const card = document.createElement('div');
            card.className = 'card';
            card.style.background = '#131b2e';
            card.innerHTML = `
                <div style="font-weight:700; color:#fff; font-size:0.95rem; margin-bottom:4px;">${sample.name}</div>
                <div style="font-size:0.78rem; color:#94a3b8; margin-bottom:8px;">${sample.description}</div>
                <div style="display:flex; gap:0.5rem; flex-wrap:wrap; font-size:0.7rem; margin-bottom:10px;">
                    <span class="brand-tag">Weather: ${sample.recommended_weather}</span>
                    <span class="brand-tag">Road: ${sample.recommended_road}</span>
                </div>
                <button class="btn btn-primary btn-sm" onclick="launchSampleSession('${sample.filename}', '${sample.recommended_weather}', '${sample.recommended_road}')">
                    ▶ Run Benchmark Video
                </button>
            `;
            container.appendChild(card);
        });
    } catch (e) {
        console.error("Failed to load sample videos:", e);
    }
}

async function launchSampleSession(videoName, weather, road) {
    const locationId = getSelectedMonitoringLocationId();
    const statusElem = document.getElementById('monitor-location-status');
    if (!locationId) {
        if (statusElem) statusElem.textContent = 'Select an available configured location before starting video analysis.';
        return;
    }

    try {
        const res = await fetch('/api/process/start', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                video_source: 'sample',
                video_name: videoName,
                location_id: locationId,
                weather: weather,
                road_condition: road,
                visibility: 'Auto',
                use_ml: false
            })
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
        if (data.success) {
            alert(`Benchmark video analysis started for ${data.location_name}. This is not a live camera feed.`);
            // Switch to Dashboard tab
            document.querySelector('[data-target="pane-dashboard"]')?.click();
            // Refresh video stream element
            const streamImg = document.getElementById('live-video-feed');
            if (streamImg) {
                streamImg.src = `/api/stream?t=${new Date().getTime()}`;
            }
        } else throw new Error(data.error || 'The video session could not be started.');
    } catch (e) {
        console.error('Failed to start benchmark video:', e);
        if (statusElem) statusElem.textContent = `Unable to start benchmark video: ${e.message || e}`;
    }
}

// Drop Zone Handler
function initDropZone() {
    const dropZone = document.getElementById('video-drop-zone');
    if (!dropZone) return;

    ['dragenter', 'dragover'].forEach(eventName => {
        dropZone.addEventListener(eventName, (e) => {
            e.preventDefault();
            e.stopPropagation();
            dropZone.style.borderColor = '#06b6d4';
            dropZone.style.background = '#1e293b';
        });
    });

    ['dragleave', 'drop'].forEach(eventName => {
        dropZone.addEventListener(eventName, (e) => {
            e.preventDefault();
            e.stopPropagation();
            dropZone.style.borderColor = '#334155';
            dropZone.style.background = '#0f172a';
        });
    });

    dropZone.addEventListener('drop', (e) => {
        const files = e.dataTransfer.files;
        if (files && files.length > 0) {
            uploadCustomVideo(files[0]);
        }
    });
}

// Upload Custom Video
async function uploadCustomVideo(file) {
    if (!file) return;
    const locationId = getSelectedMonitoringLocationId();
    if (!locationId) {
        const locationStatus = document.getElementById('monitor-location-status');
        if (locationStatus) locationStatus.textContent = 'Select an available configured location before uploading a video.';
        return;
    }
    const formData = new FormData();
    formData.append('video', file);

    const statusElem = document.getElementById('upload-status-text');
    if (statusElem) statusElem.textContent = "Uploading & verifying video...";

    try {
        const res = await fetch('/api/upload', {
            method: 'POST',
            body: formData
        });
        const data = await res.json();
        if (!res.ok || !data.success) throw new Error(data.error || `Upload failed (HTTP ${res.status})`);
        if (data.success) {
            if (statusElem) statusElem.textContent = `Uploaded ${data.display_name}. Starting analysis at the selected configured location...`;
            // Immediately start session with uploaded video
            const startResponse = await fetch('/api/process/start', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    video_source: 'upload',
                    video_name: data.filename,
                    location_id: locationId,
                    weather: 'Clear',
                    road_condition: 'Normal',
                    visibility: 'Auto'
                })
            });
            const startData = await startResponse.json();
            if (!startResponse.ok || !startData.success) {
                throw new Error(startData.error || `Video processing failed (HTTP ${startResponse.status})`);
            }
            document.querySelector('[data-target="pane-dashboard"]')?.click();
            const streamImg = document.getElementById('live-video-feed');
            if (streamImg) streamImg.src = `/api/stream?t=${new Date().getTime()}`;
        }
    } catch (err) {
        console.error('Video upload or processing failed:', err);
        if (statusElem) statusElem.textContent = `Upload or processing error: ${err.message || err}`;
    }
}

// History & Sessions Loader
async function loadHistorySessions() {
    try {
        const res = await fetch('/api/history');
        const data = await res.json();
        const tbody = document.getElementById('history-table-body');
        if (!tbody || !data.sessions) return;

        tbody.innerHTML = '';
        data.sessions.forEach(s => {
            const tr = document.createElement('tr');
            tr.innerHTML = `
                <td style="font-weight:600; color:#38bdf8;">${s.session_id}</td>
                <td>${s.video_name}</td>
                <td>${s.location_name || s.location_id}</td>
                <td>${s.created_at || 'Just now'}</td>
                <td>${s.total_vehicles_detected || 0}</td>
                <td><span class="badge ${s.avg_density === 'High' ? 'risk-high' : 'risk-low'}">${s.avg_density}</span></td>
                <td style="font-weight:700; color:${s.max_risk_score >= 70 ? '#ef4444' : s.max_risk_score >= 40 ? '#f59e0b' : '#10b981'}">
                    ${s.max_risk_score ? s.max_risk_score.toFixed(1) + '%' : 'N/A'}
                </td>
                <td>
                    <a href="/api/export/${s.session_id}" class="btn btn-sm" download>📥 Export CSV</a>
                </td>
            `;
            tbody.appendChild(tr);
        });
    } catch (e) {
        console.error("Failed to load history sessions:", e);
    }
}

async function loadRouteHistory() {
    const body = document.getElementById('route-history-body');
    if (!body) return;
    try {
        const response = await fetch('/api/routes/history?limit=30');
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || 'Could not load route history.');
        body.replaceChildren();
        (data.items || []).forEach(item => {
            const row = document.createElement('tr');
            const recommended = (item.route_options || []).find(route => route.is_recommended);
            const values = [item.created_at ? new Date(item.created_at).toLocaleString() : '—', item.origin, item.destination,
                item.result_summary?.route_count ?? 0,
                recommended ? `${recommended.route_label}: ${recommended.distance_km} km / ${recommended.travel_time_min} min` : '—'];
            values.forEach(value => { const cell = document.createElement('td'); cell.textContent = String(value ?? '—'); row.appendChild(cell); });
            body.appendChild(row);
        });
        if (!data.items?.length) {
            const row = document.createElement('tr'); const cell = document.createElement('td');
            cell.colSpan = 5; cell.textContent = 'No route searches have been saved yet.'; row.appendChild(cell); body.appendChild(row);
        }
    } catch (error) {
        body.textContent = `Route history unavailable: ${error.message}`;
    }
}

async function loadTrafficHistory() {
    const body = document.getElementById('traffic-history-body');
    if (!body) return;
    const params = new URLSearchParams({ page: String(trafficHistoryPage), page_size: '25' });
    const location = document.getElementById('traffic-history-location')?.value.trim();
    const risk = document.getElementById('traffic-history-risk')?.value;
    const start = document.getElementById('traffic-history-start')?.value;
    const end = document.getElementById('traffic-history-end')?.value;
    if (location) params.set('location', location);
    if (risk) params.set('risk_level', risk);
    if (start) params.set('start', `${start}T00:00:00`);
    if (end) params.set('end', `${end}T23:59:59`);
    try {
        const response = await fetch(`/api/traffic/history?${params}`);
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || 'Could not load traffic history.');
        body.replaceChildren();
        (data.items || []).forEach(item => {
            const row = document.createElement('tr');
            const values = [item.timestamp ? new Date(item.timestamp).toLocaleString() : '—', item.location_name || '—',
                item.vehicle_count ?? 0, item.traffic_density || '—', item.accident_risk_level || '—',
                `${Number(item.avg_speed_kmh || 0).toFixed(1)} km/h`, item.source || 'unknown'];
            values.forEach(value => { const cell = document.createElement('td'); cell.textContent = String(value); row.appendChild(cell); });
            body.appendChild(row);
        });
        if (!data.items?.length) {
            const row = document.createElement('tr'); const cell = document.createElement('td');
            cell.colSpan = 7; cell.textContent = 'No traffic readings match these filters.'; row.appendChild(cell); body.appendChild(row);
        }
        const pageLabel = document.getElementById('traffic-history-page');
        if (pageLabel) pageLabel.textContent = `Page ${data.page} · ${data.total} record(s)`;
    } catch (error) {
        body.replaceChildren(); const row = document.createElement('tr'); const cell = document.createElement('td');
        cell.colSpan = 7; cell.textContent = `Unable to load traffic history: ${error.message}`; row.appendChild(cell); body.appendChild(row);
    }
}

function changeTrafficHistoryPage(delta) {
    trafficHistoryPage = Math.max(1, trafficHistoryPage + delta);
    loadTrafficHistory();
}

// High-risk operator alarm controls. Audio starts only after an explicit user click.
function initTrafficAlarmControls() {
    const enableButton = document.getElementById('btn-enable-siren');
    enableButton?.addEventListener('click', async () => {
        try {
            const AudioContextClass = window.AudioContext || window.webkitAudioContext;
            if (!AudioContextClass) throw new Error('This browser does not support Web Audio. Try the latest Chrome or Edge.');
            if (!alarmAudioContext || alarmAudioContext.state === 'closed') alarmAudioContext = new AudioContextClass();
            if (alarmAudioContext.state !== 'running') await alarmAudioContext.resume();
            if (alarmAudioContext.state !== 'running') throw new Error('Browser audio is still blocked. Check site sound permissions and click Enable siren again.');
            alarmSoundEnabled = true;
            alarmMuted = false;
            enableButton.textContent = '🔔 Siren enabled';
            if (!playTrafficTone(false)) throw new Error('The browser did not play the test tone. Check site sound permissions and device volume.');
            updateSirenState('Audio enabled; test tone played. Check device volume if you cannot hear it.');
            await loadAlertsList(); // Immediately sound for any existing active HIGH/CRITICAL alert.
        } catch (error) {
            alarmSoundEnabled = false;
            enableButton.textContent = '🔔 Enable & test siren';
            updateSirenState(`Audio blocked: ${error.message || 'Unable to enable browser audio.'}`);
            console.error('Could not enable traffic siren:', error);
        }
    });

    const muteButton = document.getElementById('btn-mute-siren');
    muteButton?.addEventListener('click', async () => {
        alarmMuted = !alarmMuted;
        if (alarmMuted) stopCriticalAlarm();
        if (muteButton) muteButton.textContent = alarmMuted ? '🔊 Unmute alarm' : '🔇 Mute alarm';
        updateSirenState(alarmMuted ? 'Alarm muted. Visual alerts remain active.' : 'Alarm unmuted. Active critical alerts will sound.');
        if (!alarmMuted) await loadAlertsList();
    });

    document.getElementById('operator-notification-ack')?.addEventListener('click', async () => {
        if (currentUrgentAlertId !== null) await acknowledgeTrafficAlert(currentUrgentAlertId);
    });
}

function updateSirenState(message) {
    const state = document.getElementById('siren-state');
    if (state) state.textContent = message;
}

function playTrafficTone(critical = false) {
    if (!alarmSoundEnabled || alarmMuted) return false;
    if (!alarmAudioContext || alarmAudioContext.state !== 'running') {
        updateSirenState('Browser audio is blocked or suspended. Click Enable & test siren to retry.');
        return false;
    }
    try {
        const ctx = alarmAudioContext;
        const now = ctx.currentTime;
        const duration = critical ? 0.82 : 0.42;
        const oscillator = ctx.createOscillator();
        const gain = ctx.createGain();
        oscillator.type = 'triangle';
        oscillator.frequency.setValueAtTime(critical ? 620 : 760, now);
        if (critical) {
            oscillator.frequency.exponentialRampToValueAtTime(1120, now + 0.32);
            oscillator.frequency.exponentialRampToValueAtTime(620, now + 0.72);
        } else {
            oscillator.frequency.exponentialRampToValueAtTime(980, now + 0.18);
        }
        gain.gain.setValueAtTime(0.0001, now);
        gain.gain.exponentialRampToValueAtTime(0.22, now + 0.035);
        if (!critical) {
            gain.gain.setValueAtTime(0.22, now + 0.12);
            gain.gain.setValueAtTime(0.0001, now + 0.16);
            gain.gain.setValueAtTime(0.0001, now + 0.23);
            gain.gain.exponentialRampToValueAtTime(0.22, now + 0.26);
        }
        gain.gain.exponentialRampToValueAtTime(0.0001, now + duration);
        oscillator.connect(gain);
        gain.connect(ctx.destination);
        oscillator.start(now);
        oscillator.stop(now + duration + 0.02);
        return true;
    } catch (error) {
        console.warn('Traffic alarm audio error:', error);
        updateSirenState('Audio playback failed. Check browser sound permissions.');
        return false;
    }
}

function stopCriticalAlarm() {
    if (criticalAlarmTimer) window.clearInterval(criticalAlarmTimer);
    criticalAlarmTimer = null;
    currentCriticalAlertId = null;
}

function updateOperatorAlarm(alerts) {
    const active = (alerts || []).filter(a => ['New', 'Acknowledged'].includes(a.status));
    const severityRank = { CRITICAL: 3, HIGH: 2, MEDIUM: 1, LOW: 0 };
    active.sort((a, b) => {
        const aLevel = String(a.risk_level || '').toUpperCase();
        const bLevel = String(b.risk_level || '').toUpperCase();
        const severityDifference = (severityRank[bLevel] || 0) - (severityRank[aLevel] || 0);
        if (severityDifference) return severityDifference;
        return Number(b.status === 'New') - Number(a.status === 'New');
    });
    if (alarmSoundEnabled && !alarmMuted) {
        active.forEach(alertItem => {
            const alertId = String(alertItem.id ?? alertItem.alert_id ?? '');
            if (alertItem.status !== 'New' || String(alertItem.risk_level || '').toUpperCase() !== 'HIGH' ||
                !alertId || highWarningAlertIds.has(alertId)) return;
            if (playTrafficTone(false)) {
                highWarningAlertIds.add(alertId);
                updateSirenState('HIGH-risk warning sounded once.');
            }
        });
    }
    const urgent = active.find(a => ['HIGH', 'CRITICAL'].includes(String(a.risk_level || '').toUpperCase()));
    const critical = active.find(a => String(a.risk_level || '').toUpperCase() === 'CRITICAL' && a.status === 'New');
    const panel = document.getElementById('operator-notification');
    const ackButton = document.getElementById('operator-notification-ack');
    if (!urgent) {
        currentUrgentAlertId = null;
        if (panel) panel.style.display = 'none';
        stopCriticalAlarm();
        return;
    }

    currentUrgentAlertId = urgent.id;
    if (panel) panel.style.display = 'block';
    const level = String(urgent.risk_level || '').toUpperCase();
    const title = document.getElementById('operator-notification-title');
    const detail = document.getElementById('operator-notification-detail');
    const action = document.getElementById('operator-notification-action');
    if (title) title.textContent = `${level}-RISK TRAFFIC ALERT`;
    if (detail) {
        const when = urgent.timestamp ? new Date(urgent.timestamp).toLocaleString() : 'Time unavailable';
        detail.textContent = `${urgent.location_name || 'Unknown location'} · Score ${Number(urgent.risk_score || 0).toFixed(1)}/100 · ${when} · ${urgent.message || ''}`;
    }
    if (action) action.textContent = `Recommended action: ${urgent.recommended_action || 'Review the camera feed.'}`;
    if (ackButton) {
        ackButton.disabled = urgent.status !== 'New';
        ackButton.textContent = urgent.status === 'New' ? 'Acknowledge alert' : 'Alert acknowledged';
    }

    if (critical && alarmSoundEnabled && !alarmMuted) {
        const criticalId = critical.id ?? critical.alert_id;
        if (currentCriticalAlertId !== criticalId) {
            stopCriticalAlarm();
            currentCriticalAlertId = criticalId;
        }
        if (alarmSoundEnabled && !alarmMuted && !criticalAlarmTimer) {
            if (playTrafficTone(true)) {
                criticalAlarmTimer = window.setInterval(() => playTrafficTone(true), 1800);
                updateSirenState('CRITICAL siren repeating until acknowledged or muted.');
            }
        }
    } else {
        stopCriticalAlarm();
    }
}

async function acknowledgeTrafficAlert(alertId) {
    try {
        const response = await fetch(`/api/alerts/${encodeURIComponent(alertId)}/acknowledge`, {
            method: 'POST', credentials: 'same-origin'
        });
        const result = await response.json();
        if (!response.ok) throw new Error(result.error || 'Could not acknowledge alert.');
        if (!result.success) throw new Error(result.message || 'The alert was not acknowledged.');
        if (String(currentCriticalAlertId) === String(alertId)) stopCriticalAlarm();
        await loadAlertsList();
    } catch (error) {
        console.error('Could not acknowledge traffic alert:', error);
        updateSirenState(`Alert acknowledgement failed: ${error.message}`);
        alert(error.message);
    }
}

async function resolveTrafficAlert(alertId) {
    try {
        const response = await fetch(`/api/alerts/${encodeURIComponent(alertId)}/resolve`, {
            method: 'POST', credentials: 'same-origin'
        });
        const result = await response.json();
        if (!response.ok) throw new Error(result.error || 'Could not resolve alert.');
        if (!result.success) throw new Error(result.message || 'The alert was not resolved.');
        if (String(currentCriticalAlertId) === String(alertId)) stopCriticalAlarm();
        await loadAlertsList();
    } catch (error) {
        console.error('Could not resolve traffic alert:', error);
        updateSirenState(`Alert resolution failed: ${error.message}`);
        alert(error.message);
    }
}

// Alerts list uses DOM text nodes (not untrusted HTML) and supports filters/history.
async function loadAlertsList() {
    if (alertsRequestInFlight) return;
    alertsRequestInFlight = true;
    try {
        const res = await fetch('/api/alerts?limit=100', { credentials: 'same-origin' });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || `Alerts API returned ${res.status}`);
        if (!Array.isArray(data.alerts)) throw new Error('Alerts API returned an invalid response.');
        const container = document.getElementById('alerts-container');
        if (!container) return;
        updateOperatorAlarm(data.alerts);
        const levelFilter = document.getElementById('alert-filter-level')?.value || '';
        const statusFilter = document.getElementById('alert-filter-status')?.value || '';
        const visible = data.alerts.filter(a => (!levelFilter || a.risk_level === levelFilter) && (!statusFilter || a.status === statusFilter));
        container.replaceChildren();
        if (visible.length === 0) {
            const empty = document.createElement('div');
            empty.style.cssText = 'color:#64748b;font-size:.85rem;padding:.5rem 0;';
            empty.textContent = 'No alerts match the selected filters.';
            container.appendChild(empty);
            return;
        }
        visible.forEach(alertItem => {
            const card = document.createElement('div');
            card.className = 'alert-box';
            const level = String(alertItem.risk_level || 'MEDIUM').toUpperCase();
            card.style.borderColor = level === 'CRITICAL' || level === 'HIGH' ? '#ef4444' : level === 'MEDIUM' ? '#f59e0b' : '#64748b';
            const heading = document.createElement('div');
            heading.className = 'alert-title';
            const title = document.createElement('span');
            title.textContent = `${level} · ${alertItem.location_name || 'Unspecified location'}`;
            const time = document.createElement('span');
            time.style.cssText = 'font-size:.72rem;margin-left:auto;color:#94a3b8;';
            time.textContent = alertItem.timestamp ? new Date(alertItem.timestamp).toLocaleString() : 'Time unavailable';
            heading.append(title, time);
            const reason = document.createElement('div');
            reason.className = 'alert-content';
            reason.textContent = `${alertItem.message || 'Traffic risk condition detected.'} · Score: ${Number(alertItem.risk_score || 0).toFixed(1)}/100`;
            const action = document.createElement('div');
            action.style.cssText = 'margin-top:4px;font-size:.75rem;color:#67e8f9;';
            action.textContent = `Recommended action: ${alertItem.recommended_action || 'Review the monitoring feed.'}`;
            const status = document.createElement('div');
            status.style.cssText = 'margin-top:4px;font-size:.75rem;color:#94a3b8;';
            status.textContent = `Status: ${alertItem.status || 'New'}${alertItem.acknowledged_at ? ` · Acknowledged ${new Date(alertItem.acknowledged_at).toLocaleString()}` : ''}`;
            const controls = document.createElement('div');
            controls.style.cssText = 'display:flex;gap:.5rem;margin-top:.55rem;flex-wrap:wrap;';
            if (alertItem.status === 'New') {
                const ack = document.createElement('button'); ack.className = 'btn btn-sm'; ack.textContent = 'Acknowledge';
                ack.addEventListener('click', () => acknowledgeTrafficAlert(alertItem.id)); controls.appendChild(ack);
            }
            if (['New', 'Acknowledged'].includes(alertItem.status)) {
                const resolve = document.createElement('button'); resolve.className = 'btn btn-sm'; resolve.textContent = 'Mark resolved';
                resolve.addEventListener('click', () => resolveTrafficAlert(alertItem.id)); controls.appendChild(resolve);
            }
            card.append(heading, reason, action, status, controls);
            container.appendChild(card);
        });
    } catch (e) {
        console.error('Failed to load alerts:', e);
        const container = document.getElementById('alerts-container');
        if (container) container.textContent = `Unable to load alert history: ${e.message}`;
    } finally {
        alertsRequestInFlight = false;
    }
}

// Route Optimization & Detour Advisory
function clearRoutePredictionResults() {
    window.clearRoutePathsOnMap?.();
    const candidatePicker = document.getElementById('route-candidate-picker');
    if (candidatePicker) candidatePicker.style.display = 'none';
    document.getElementById('route-candidate-options')?.replaceChildren();
    ['fastest-time-text', 'fastest-dist-text', 'fastest-risk-text',
        'alternative-time-text', 'alternative-dist-text', 'alternative-risk-text'].forEach(id => {
        const element = document.getElementById(id);
        if (element) element.textContent = '--';
    });
    ['fastest-path-text', 'alternative-path-text'].forEach(id => {
        const element = document.getElementById(id);
        if (element) element.textContent = '--';
    });
    ['fastest-route-badge', 'alternative-route-badge'].forEach(id => {
        const element = document.getElementById(id);
        if (element) {
            element.textContent = '—';
            element.className = 'risk-level-badge';
        }
    });
    const detourBanner = document.getElementById('route-detour-banner');
    if (detourBanner) detourBanner.style.display = 'none';
    const riskBasis = document.getElementById('route-risk-basis');
    if (riskBasis) riskBasis.textContent = '';
    const routeList = document.getElementById('route-comparison-list');
    if (routeList) routeList.replaceChildren();
    const recommendation = document.getElementById('route-recommendation-summary');
    if (recommendation) recommendation.textContent = 'Balanced route recommendation will appear here.';
}

function chooseRouteCandidate(candidates, locationLabel) {
    const panel = document.getElementById('route-candidate-picker');
    const heading = document.getElementById('route-candidate-heading');
    const options = document.getElementById('route-candidate-options');
    const cancelButton = document.getElementById('route-candidate-cancel');
    if (!panel || !heading || !options || !cancelButton) {
        return Promise.reject(new Error('Location selection controls are unavailable. Reload the dashboard and try again.'));
    }

    const routePane = document.getElementById('pane-routing');
    if (routePane && !routePane.classList.contains('active')) {
        document.querySelector('.nav-tab[data-target="pane-routing"]')?.click();
    }

    heading.textContent = `Choose the correct ${locationLabel}:`;
    options.replaceChildren();
    panel.style.display = 'block';
    const status = document.getElementById('route-prediction-status');
    if (status) status.textContent = `Select the correct ${locationLabel} from the matches below.`;

    return new Promise(resolve => {
        let settled = false;
        const finish = candidate => {
            if (settled) return;
            settled = true;
            cancelButton.removeEventListener('click', cancelSelection);
            panel.style.display = 'none';
            options.replaceChildren();
            resolve(candidate);
        };
        const cancelSelection = () => finish(null);

        candidates.forEach((candidate, index) => {
            const button = document.createElement('button');
            button.type = 'button';
            button.className = 'btn btn-sm';
            button.style.textAlign = 'left';
            button.textContent = `${index + 1}. ${candidate.display_name || candidate.name}`;
            button.addEventListener('click', () => finish(candidate), { once: true });
            options.appendChild(button);
        });
        cancelButton.addEventListener('click', cancelSelection, { once: true });
    });
}

async function computeRouteOptimization() {
    const originInput = document.getElementById('route-origin-custom');
    const destinationInput = document.getElementById('route-destination-custom');
    const origin = originInput?.value.trim() || '';
    const dest = destinationInput?.value.trim() || '';
    const status = document.getElementById('route-prediction-status');
    const predictButton = document.getElementById('btn-optimize-route');
    if (!origin || !dest) {
        clearRoutePredictionResults();
        if (status) status.textContent = 'Enter both an origin and destination.';
        return;
    }
    try {
        if (status) status.textContent = 'Finding location matches and actual road routes…';
        if (predictButton) predictButton.disabled = true;
        clearRoutePredictionResults();
        const payload = { origin, destination: dest };
        let data;
        for (let attempt = 0; attempt < 3; attempt++) {
            const res = await fetch('/api/routes/optimize', {
                method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload)
            });
            data = await res.json();
            if (data.needs_selection && Array.isArray(data.candidates)) {
                const label = data.needs_selection === 'origin' ? 'starting location' : 'destination';
                const selected = await chooseRouteCandidate(data.candidates, label);
                if (!selected) {
                    throw new Error('Location selection cancelled. Please enter a more specific address.');
                }
                if (data.needs_selection === 'origin') payload.origin_selected = selected;
                else payload.destination_selected = selected;
                continue;
            }
            if (!res.ok || data.error) throw new Error(data.error || `Route service returned HTTP ${res.status}.`);
            break;
        }
        if (!data || data.needs_selection || !data.routes?.length) throw new Error('No usable road routes were returned.');
        const fastest = data.fastest_route || data.routes[0];
        const recommended = data.balanced_route || fastest;
        const alternative = data.routes.find(r => r.route_number !== fastest.route_number) || null;
        const setText = (id, value) => { const el = document.getElementById(id); if (el) el.textContent = value; };
        setText('fastest-time-text', `${fastest.travel_time_min} min`);
        setText('fastest-dist-text', `${fastest.distance_km} km`);
        setText('fastest-risk-text', 'Unavailable');
        setText('fastest-path-text', `${data.origin.name} → ${data.destination.name}`);
        setText('fastest-route-badge', 'FASTEST · RISK N/A');
        const fastestBadge = document.getElementById('fastest-route-badge');
        if (fastestBadge) fastestBadge.className = 'risk-level-badge';
        setText('alternative-time-text', alternative ? `${alternative.travel_time_min} min` : 'No alternative available');
        setText('alternative-dist-text', alternative ? `${alternative.distance_km} km` : '—');
        setText('alternative-risk-text', 'Unavailable');
        setText('alternative-path-text', alternative ? `${data.origin.name} → ${data.destination.name}` : 'The routing service returned only one route.');
        setText('alternative-route-badge', alternative ? 'ACTUAL ROUTE OPTION' : 'NOT AVAILABLE');
        const alternativeBadge = document.getElementById('alternative-route-badge');
        if (alternativeBadge) alternativeBadge.className = 'risk-level-badge';
        const recommendation = document.getElementById('route-recommendation-summary');
        if (recommendation) recommendation.textContent = `BALANCED RECOMMENDATION: ${recommended.route_label} · ${recommended.distance_km} km · ${recommended.travel_time_min} min · score ${recommended.balanced_score}/100. ${data.recommendation_basis}`;
        const comparison = document.getElementById('route-comparison-list');
        if (comparison) {
            comparison.replaceChildren();
            const heading = document.createElement('strong'); heading.textContent = 'Available route comparison'; comparison.appendChild(heading);
            data.routes.forEach(route => {
                const row = document.createElement('div');
                row.style.cssText = 'padding:.55rem .65rem;margin-top:.35rem;border:1px solid var(--border-color);border-radius:6px;font-size:.8rem;color:#cbd5e1;';
                row.textContent = `${route.route_label}${route.route_number === recommended.route_number ? ' · RECOMMENDED' : ''}: ${route.distance_km} km · ${route.travel_time_min} min · balanced score ${route.balanced_score}/100 · traffic: unavailable · route risk: unavailable`;
                comparison.appendChild(row);
            });
        }
        const banner = document.getElementById('route-detour-banner');
        const bannerText = document.getElementById('route-detour-text');
        if (banner && bannerText) {
            banner.style.display = recommended.route_number !== fastest.route_number ? 'block' : 'none';
            bannerText.textContent = recommended.route_number !== fastest.route_number ? data.detour_advisory : '';
        }
        window.renderRoutePathsOnMap?.(data.routes, null, data.origin, data.destination);
        setText('route-prediction-status', `${data.origin.name} to ${data.destination.name}. ${data.travel_time_basis}`);
        setText('route-risk-basis', `${data.risk_basis} ${data.traffic_basis}`);
    } catch (error) {
        console.error('Route calculation error:', error);
        clearRoutePredictionResults();
        if (status) status.textContent = `Route calculation failed: ${error.message}`;
    } finally {
        if (predictButton) predictButton.disabled = false;
    }
}

// Corridors Table Loader
async function loadCorridorsTable() {
    try {
        const res = await fetch('/api/routes/network');
        const data = await res.json();
        const tbody = document.getElementById('corridors-table-body');
        if (!tbody || !data.edges) return;

        tbody.innerHTML = '';
        if (data.edges.length === 0) {
            const row = document.createElement('tr'); const cell = document.createElement('td');
            cell.colSpan = 6; cell.textContent = data.notice || 'No verified road network segments are configured.';
            row.appendChild(cell); tbody.appendChild(row); return;
        }
        data.edges.forEach(e => {
            const tr = document.createElement('tr');
            tr.innerHTML = `
                <td style="font-weight:600; color:#38bdf8;">${e.name}</td>
                <td>${e.distance_km} km</td>
                <td>${e.speed_limit_kmh} km/h</td>
                <td style="color:#67e8f9; font-weight:700;">${e.effective_speed_kmh} km/h</td>
                <td><span class="badge ${e.congestion_level === 'High' ? 'risk-high' : e.congestion_level === 'Medium' ? 'risk-medium' : 'risk-low'}">${e.congestion_level}</span></td>
                <td style="font-weight:700; color:${e.current_risk >= 70 ? '#ef4444' : e.current_risk >= 40 ? '#f59e0b' : '#10b981'}">
                    ${e.current_risk}%
                </td>
            `;
            tbody.appendChild(tr);
        });
    } catch (e) {
        console.error("Failed to load corridors:", e);
    }
}

// Congestion Forecast Loader
async function loadCongestionForecast() {
    try {
        const res = await fetch('/api/congestion/forecast');
        const data = await res.json();
        const container = document.getElementById('forecast-cards-container');
        if (!container || !data.horizons) return;

        container.replaceChildren();
        if (!data.available || data.horizons.length === 0) {
            container.textContent = data.message || 'Start a video session to view estimates.';
            return;
        }
        data.horizons.forEach(h => {
            const color = h.congestion_level === 'High' ? '#ef4444' : h.congestion_level === 'Medium' ? '#f59e0b' : '#10b981';
            const card = document.createElement('div');
            card.className = 'card';
            card.style.background = '#0f172a';
            card.style.border = `1px solid ${color}50`;
            card.innerHTML = `
                <div style="font-size:0.8rem; font-weight:700; color:#94a3b8; text-transform:uppercase;">${h.label}</div>
                <div style="font-size:1.8rem; font-weight:800; color:${color}; margin:6px 0;">
                    ${h.predicted_density}% <span style="font-size:0.9rem; font-weight:600;">Density</span>
                </div>
                <div style="font-size:0.8rem; color:#cbd5e1; margin-bottom:4px;">
                    Est. Queued Vehicles: <b style="color:#fff;">${h.predicted_queue_vehicles}</b>
                </div>
                <div style="font-size:0.75rem; color:#94a3b8; margin-bottom:8px;">
                    Projected Delay: <b style="color:#67e8f9;">+${h.delay_estimate_min} min</b>
                </div>
                <div>
                    <span class="badge ${h.congestion_level === 'High' ? 'risk-high' : h.congestion_level === 'Medium' ? 'risk-medium' : 'risk-low'}">
                        ${h.congestion_level.toUpperCase()} CONGESTION
                    </span>
                </div>
            `;
            container.appendChild(card);
        });
    } catch (e) {
        console.error("Forecast load error:", e);
    }
}

// Smart Signals Status Loader
async function loadSignalsStatus() {
    try {
        const res = await fetch('/api/signals/status');
        const data = await res.json();
        const container = document.getElementById('signals-grid-container');
        if (!container || !data.signals) return;

        container.replaceChildren();
        if (!data.available || data.signals.length === 0) {
            container.textContent = data.message || 'Start a video session to view the signal timing simulation.';
            return;
        }
        data.signals.forEach(s => {
            const isGreen = s.light_state === 'GREEN';
            const isYellow = s.light_state === 'YELLOW';
            const isRed = s.light_state === 'RED';

            const card = document.createElement('div');
            card.className = 'card';
            card.style.background = '#131b2e';
            card.innerHTML = `
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
                    <span style="font-weight:700; color:#fff; font-size:0.88rem;">${s.junction_name.split(' - ')[0]}</span>
                    <span class="brand-tag">${s.coordination_mode}</span>
                </div>

                <!-- Signal Graphic -->
                <div style="display:flex; align-items:center; gap:12px; margin:10px 0; background:#0b0f19; padding:8px 12px; border-radius:8px;">
                    <div style="display:flex; gap:6px;">
                        <span style="width:14px; height:14px; border-radius:50%; background:${isRed ? '#ef4444' : '#450a0a'}; box-shadow:${isRed ? '0 0 10px #ef4444' : 'none'};"></span>
                        <span style="width:14px; height:14px; border-radius:50%; background:${isYellow ? '#f59e0b' : '#451a03'}; box-shadow:${isYellow ? '0 0 10px #f59e0b' : 'none'};"></span>
                        <span style="width:14px; height:14px; border-radius:50%; background:${isGreen ? '#10b981' : '#022c22'}; box-shadow:${isGreen ? '0 0 10px #10b981' : 'none'};"></span>
                    </div>
                    <div style="margin-left:auto; font-size:1.4rem; font-weight:800; color:${isGreen ? '#10b981' : isYellow ? '#f59e0b' : '#ef4444'};">
                        ${s.time_remaining_sec}s
                    </div>
                </div>

                <div style="font-size:0.75rem; color:#94a3b8; margin-bottom:4px;">
                    Active: <b style="color:#fff;">${s.current_phase}</b>
                </div>
                <div style="font-size:0.75rem; color:#94a3b8; margin-bottom:8px;">
                    Queue: <b style="color:#f59e0b;">${s.queue_length_vehicles} veh</b> | Green Split: <b style="color:#10b981;">${s.allocated_green_sec}s</b>
                </div>
                <div style="font-size:0.72rem; color:#67e8f9; line-height:1.3; background:rgba(6,182,212,0.08); padding:6px; border-radius:4px;">
                    🤖 ${s.ai_recommendation}
                </div>
            `;
            container.appendChild(card);
        });
    } catch (e) {
        console.error("Signal load error:", e);
    }
}
