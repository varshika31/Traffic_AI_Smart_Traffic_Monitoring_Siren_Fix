// GIS Traffic Risk & Accident Map using Leaflet.js
let trafficMap = null;
let markersLayer = null;
let segmentsLayer = null;

function escapeMapHtml(value) {
    return String(value ?? '').replace(/[&<>"']/g, ch => ({
        '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
    }[ch]));
}

document.addEventListener('DOMContentLoaded', () => {
    initTrafficMap();
});

function initTrafficMap() {
    const mapContainer = document.getElementById('traffic-map');
    if (!mapContainer) return;

    try {
        // Hyderabad locality references are separate from surveyed camera coordinates.
        trafficMap = L.map('traffic-map').setView([17.4375012, 78.4482505], 12);
        window.trafficMap = trafficMap;

        L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
            attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>',
            maxZoom: 19
        }).addTo(trafficMap);

        markersLayer = L.layerGroup().addTo(trafficMap);
        segmentsLayer = L.layerGroup().addTo(trafficMap);

        loadMapLocations();
        enableMapClickDestinationPicker();
        // Periodically refresh map marker colors based on latest risk scores
        setInterval(loadMapLocations, 6000);
    } catch (e) {
        console.error("Leaflet map initialization error:", e);
        mapContainer.innerHTML = `
            <div style="padding:2rem; text-align:center; color:#94a3b8;">
                <p>Map loading fallback: OpenStreetMap tiles are currently rendered in offline simulation mode.</p>
            </div>
        `;
    }
}

async function loadMapLocations() {
    if (!trafficMap || !markersLayer) return;

    try {
        const res = await fetch('/api/locations');
        const data = await res.json();
        if (!data.locations) return;

        markersLayer.clearLayers();
        segmentsLayer.clearLayers();

        data.locations.filter(loc => {
            const hasReference = loc.junction_lat !== null && loc.junction_lng !== null &&
                Number.isFinite(Number(loc.junction_lat)) && Number.isFinite(Number(loc.junction_lng));
            const hasVerifiedCamera = loc.location_verified === true && loc.lat !== null && loc.lng !== null &&
                Number.isFinite(Number(loc.lat)) && Number.isFinite(Number(loc.lng));
            return hasReference || hasVerifiedCamera;
        }).forEach(loc => {
            const hasReference = loc.junction_lat !== null && loc.junction_lng !== null &&
                Number.isFinite(Number(loc.junction_lat)) && Number.isFinite(Number(loc.junction_lng));
            const showCameraMarker = loc.location_verified === true &&
                loc.lat !== null && loc.lng !== null &&
                Number.isFinite(Number(loc.lat)) && Number.isFinite(Number(loc.lng));
            const markerLat = Number(showCameraMarker ? loc.lat : loc.junction_lat);
            const markerLng = Number(showCameraMarker ? loc.lng : loc.junction_lng);
            const riskAvailable = Boolean(loc.updated_at);
            const risk = riskAvailable ? Number(loc.current_risk_score || 0) : null;
            const color = !riskAvailable ? '#64748b' : risk >= 70 ? '#ef4444' : risk >= 40 ? '#f59e0b' : '#10b981';

            // Marker color represents the latest recorded prototype risk index only.
            // No hazard radius or accident hotspot is inferred from a camera point.
            // Custom HTML Pin Marker
            const iconHtml = `
                <div style="
                    background: ${color};
                    width: 28px;
                    height: 28px;
                    border-radius: 50%;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    color: #fff;
                    font-size: 13px;
                    font-weight: bold;
                    box-shadow: 0 0 14px ${color};
                    border: 2px solid #fff;
                ">
                    ${riskAvailable && risk >= 70 ? '!' : showCameraMarker ? '📹' : '📍'}
                </div>
            `;
            const customIcon = L.divIcon({
                html: iconHtml,
                className: 'custom-traffic-pin',
                iconSize: [28, 28],
                iconAnchor: [14, 14]
            });

            const marker = L.marker([markerLat, markerLng], { icon: customIcon });
            const coordinateDescription = showCameraMarker
                ? 'Surveyed camera coordinate; this does not confirm that a live camera feed is connected.'
                : `Approximate ${escapeMapHtml(loc.junction_reference_kind || 'locality')} reference; not a surveyed camera coordinate. Source: ${escapeMapHtml(loc.junction_coordinate_source || 'unknown')}.`;

            const popupContent = `
                <div style="color:#0f172a; min-width:210px; font-family:sans-serif;">
                    <div style="font-weight:bold; font-size:14px; margin-bottom:4px; color:#1e293b;">
                        ${escapeMapHtml(loc.name)}
                    </div>
                    <div style="font-size:11px; color:#475569; margin-bottom:6px;">
                        ${coordinateDescription}
                    </div>
                    <div style="display:flex; justify-content:space-between; margin-bottom:6px; font-size:12px;">
                        <span>Traffic risk index:</span>
                        <strong style="color:${color}; font-size:13px;">${riskAvailable ? `${risk.toFixed(0)}/100 (${escapeMapHtml(loc.current_risk_level)})` : 'Not yet measured'}</strong>
                    </div>
                    <div style="font-size:12px; color:#475569; margin-bottom:4px;">
                        • Density: <b>${escapeMapHtml(loc.current_density || 'Unknown')}</b><br>
                        • Speed limit: <b>${loc.speed_limit ?? 'Not configured'}</b><br>
                        • Historical incidents: <b>${loc.accident_history ?? 'Not available'}</b>
                    </div>
                </div>
            `;

            marker.bindPopup(popupContent);
            marker.addTo(markersLayer);
        });

        // No illustrative/fabricated road segments are drawn. Route lines come from OSRM only.

    } catch (e) {
        console.error("Failed to load map locations:", e);
    }
}

async function switchCameraFromMap(locId, locName, videoName) {
    if (!videoName) videoName = 'traffic_sample_highway.mp4';
    try {
        await fetch('/api/process/start', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                video_source: 'sample',
                video_name: videoName,
                location_id: locId,
                weather: 'Clear',
                road_condition: 'Normal',
                visibility: 'Auto'
            })
        });
        document.querySelector('[data-target="pane-dashboard"]')?.click();
        const streamImg = document.getElementById('live-video-feed');
        if (streamImg) streamImg.src = `/api/stream?t=${new Date().getTime()}`;
    } catch (e) {
        alert("Failed to switch camera feed: " + e);
    }
}

let routeLayer = null;
let routePinsLayer = null;
let routeBounds = null;
let mapClickStep = 0;

let routePreviewMap = null;
let previewRouteLayer = null;
let previewRoutePinsLayer = null;
let previewRouteBounds = null;

function initRoutePreviewMap() {
    const container = document.getElementById('route-preview-map');
    if (!container || routePreviewMap) return;

    try {
        routePreviewMap = L.map('route-preview-map').setView([17.385, 78.4867], 10);
        window.routePreviewMap = routePreviewMap;

        L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
            attribution: '&copy; OpenStreetMap contributors',
            maxZoom: 19
        }).addTo(routePreviewMap);

        previewRouteLayer = L.layerGroup().addTo(routePreviewMap);
        previewRoutePinsLayer = L.layerGroup().addTo(routePreviewMap);
    } catch (e) {
        console.error("Preview map init error:", e);
    }
}

window.clearRoutePathsOnMap = function() {
    routeBounds = null;
    previewRouteBounds = null;
    routeLayer?.clearLayers();
    routePinsLayer?.clearLayers();
    previewRouteLayer?.clearLayers();
    previewRoutePinsLayer?.clearLayers();
};

window.renderRoutePathsOnMap = function(routesOrFastest, alternativeRoute, originGeo, destGeo) {
    const routeList = Array.isArray(routesOrFastest) ? routesOrFastest : [routesOrFastest, alternativeRoute].filter(Boolean);
    initRoutePreviewMap();

    window.clearRoutePathsOnMap();
    if (trafficMap && !routeLayer) {
        routeLayer = L.layerGroup().addTo(trafficMap);
    }
    if (trafficMap && !routePinsLayer) {
        routePinsLayer = L.layerGroup().addTo(trafficMap);
    }

    if (routePreviewMap && !previewRouteLayer) {
        previewRouteLayer = L.layerGroup().addTo(routePreviewMap);
    }
    if (routePreviewMap && !previewRoutePinsLayer) {
        previewRoutePinsLayer = L.layerGroup().addTo(routePreviewMap);
    }

    // 1. Draw Exact Origin & Destination Pins
    if (originGeo && Number.isFinite(Number(originGeo.lat)) && Number.isFinite(Number(originGeo.lng))) {
        const origIconHtml = '<div style="background:#10b981; color:#fff; font-weight:bold; width:30px; height:30px; border-radius:50%; display:flex; align-items:center; justify-content:center; box-shadow:0 0 12px #10b981; border:2px solid #fff; font-size:12px;">📍A</div>';
        const origIcon = L.divIcon({ html: origIconHtml, className: 'origin-exact-pin', iconSize: [30, 30], iconAnchor: [15, 15] });

        if (routePinsLayer) {
            L.marker([originGeo.lat, originGeo.lng], { icon: origIcon })
                .bindPopup(`<b>Start Point (Origin):</b><br>${escapeMapHtml(originGeo.name || 'Origin')}`)
                .addTo(routePinsLayer);
        }
        if (previewRoutePinsLayer) {
            L.marker([originGeo.lat, originGeo.lng], { icon: origIcon })
                .bindPopup(`<b>Start Point (Origin):</b><br>${escapeMapHtml(originGeo.name || 'Origin')}`)
                .addTo(previewRoutePinsLayer);
        }
    }

    if (destGeo && Number.isFinite(Number(destGeo.lat)) && Number.isFinite(Number(destGeo.lng))) {
        const destIconHtml = '<div style="background:#ef4444; color:#fff; font-weight:bold; width:30px; height:30px; border-radius:50%; display:flex; align-items:center; justify-content:center; box-shadow:0 0 12px #ef4444; border:2px solid #fff; font-size:12px;">🏁B</div>';
        const destIcon = L.divIcon({ html: destIconHtml, className: 'dest-exact-pin', iconSize: [30, 30], iconAnchor: [15, 15] });

        if (routePinsLayer) {
            L.marker([destGeo.lat, destGeo.lng], { icon: destIcon })
                .bindPopup(`<b>End Point (Destination):</b><br>${escapeMapHtml(destGeo.name || 'Destination')}`)
                .addTo(routePinsLayer);
        }
        if (previewRoutePinsLayer) {
            L.marker([destGeo.lat, destGeo.lng], { icon: destIcon })
                .bindPopup(`<b>End Point (Destination):</b><br>${escapeMapHtml(destGeo.name || 'Destination')}`)
                .addTo(previewRoutePinsLayer);
        }
    }

    // Plot every actual route returned by OSRM. No synthetic route is drawn.
    routeList.forEach((route, index) => {
        if (!route?.path_coordinates || route.path_coordinates.length < 2) return;
        const color = route.color || ['#06b6d4', '#a78bfa', '#f59e0b', '#e879f9'][index % 4];
        const label = route.route_label || `Route ${index + 1}`;
        const tooltip = `${label}${route.is_recommended ? ' · BALANCED RECOMMENDATION' : ''}: ${route.travel_time_min} min · ${route.distance_km} km · route-specific risk unavailable`;
        const style = { color, weight: route.is_recommended ? 7 : index === 0 ? 6 : 5, opacity: 0.9, dashArray: index === 0 ? null : '7, 7' };
        if (routeLayer) {
            const line = L.polyline(route.path_coordinates, style).bindTooltip(tooltip).addTo(routeLayer);
            routeBounds = routeBounds ? routeBounds.extend(line.getBounds()) : line.getBounds();
        }
        if (previewRouteLayer) {
            const line = L.polyline(route.path_coordinates, style).bindTooltip(tooltip).addTo(previewRouteLayer);
            previewRouteBounds = previewRouteBounds ? previewRouteBounds.extend(line.getBounds()) : line.getBounds();
        }
    });

    window.refreshRouteMap();
    window.refreshRoutePreviewMap();
};

window.refreshRouteMap = function() {
    if (!trafficMap) return;
    trafficMap.invalidateSize();
    if (routeBounds && routeBounds.isValid()) {
        trafficMap.fitBounds(routeBounds, { padding: [50, 50] });
    }
};

window.refreshRoutePreviewMap = function() {
    initRoutePreviewMap();
    if (!routePreviewMap) return;
    routePreviewMap.invalidateSize();
    if (previewRouteBounds && previewRouteBounds.isValid()) {
        routePreviewMap.fitBounds(previewRouteBounds, { padding: [40, 40] });
    }
};

// Map click listener: Click map to set exact start and end points
function enableMapClickDestinationPicker() {
    if (!trafficMap) return;
    trafficMap.on('click', function(e) {
        const lat = e.latlng.lat.toFixed(5);
        const lng = e.latlng.lng.toFixed(5);
        const origInput = document.getElementById('route-origin-custom');
        const destInput = document.getElementById('route-destination-custom');
        const mapOrigInput = document.getElementById('map-quick-origin');
        const mapDestInput = document.getElementById('map-quick-destination');

        if (mapClickStep === 0) {
            if (origInput) origInput.value = `${lat}, ${lng}`;
            if (mapOrigInput) mapOrigInput.value = `${lat}, ${lng}`;
            mapClickStep = 1;
            alert(`📍 Exact Origin set to (${lat}, ${lng}). Now click another point on the map to set Destination.`);
        } else {
            if (destInput) destInput.value = `${lat}, ${lng}`;
            if (mapDestInput) mapDestInput.value = `${lat}, ${lng}`;
            mapClickStep = 0;
            alert(`🏁 Exact Destination set to (${lat}, ${lng}). Calculating exact route prediction...`);
            if (window.computeRouteOptimization) {
                window.computeRouteOptimization();
            }
        }
    });
}

// Quick Route Planner directly on GIS Map Tab
window.triggerQuickMapRoute = async function() {
    const originValue = document.getElementById('map-quick-origin')?.value.trim() || '';
    const destinationValue = document.getElementById('map-quick-destination')?.value.trim() || '';
    const status = document.getElementById('map-route-quick-status');
    const originInput = document.getElementById('route-origin-custom');
    const destinationInput = document.getElementById('route-destination-custom');
    if (!originValue || !destinationValue) {
        if (status) status.textContent = 'Enter both origin and destination.';
        return;
    }
    if (originInput) originInput.value = originValue;
    if (destinationInput) destinationInput.value = destinationValue;
    if (status) status.textContent = 'Calculating actual road routes…';
    if (window.computeRouteOptimization) {
        await window.computeRouteOptimization();
        if (status) status.textContent = document.getElementById('route-prediction-status')?.textContent || 'Route search complete.';
    } else if (status) {
        status.textContent = 'Route planner is not available on this page.';
    }
};
