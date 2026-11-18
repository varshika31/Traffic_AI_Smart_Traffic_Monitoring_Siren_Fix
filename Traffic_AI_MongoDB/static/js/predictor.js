// Standalone Interactive Accident Prediction Module
let factorRadarChart = null;

document.addEventListener('DOMContentLoaded', () => {
    initPredictorListeners();
    initRadarChart();
    runInteractivePrediction();
});

function initPredictorListeners() {
    const inputs = [
        'calc-density-select', 'calc-speed-slider', 'calc-visibility-select',
        'calc-weather-select', 'calc-road-select', 'calc-ml-toggle'
    ];

    inputs.forEach(id => {
        const el = document.getElementById(id);
        if (el) {
            el.addEventListener('input', () => {
                if (id === 'calc-speed-slider') {
                    document.getElementById('calc-speed-val').textContent = `${el.value} km/h`;
                }
                runInteractivePrediction();
            });
        }
    });

    // Preset buttons
    document.querySelectorAll('.preset-pill').forEach(btn => {
        btn.addEventListener('click', () => {
            document.querySelectorAll('.preset-pill').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            applyPreset(btn.getAttribute('data-preset'));
        });
    });
}

function applyPreset(presetName) {
    const densityEl = document.getElementById('calc-density-select');
    const speedEl = document.getElementById('calc-speed-slider');
    const speedVal = document.getElementById('calc-speed-val');
    const visEl = document.getElementById('calc-visibility-select');
    const weatherEl = document.getElementById('calc-weather-select');
    const roadEl = document.getElementById('calc-road-select');

    if (presetName === 'clear_highway') {
        densityEl.value = 'Low';
        speedEl.value = 65;
        speedVal.textContent = '65 km/h';
        visEl.value = 'Clear';
        weatherEl.value = 'Clear';
        roadEl.value = 'Normal';
    } else if (presetName === 'storm_hydroplane') {
        densityEl.value = 'High';
        speedEl.value = 75;
        speedVal.textContent = '75 km/h';
        visEl.value = 'Obstructed';
        weatherEl.value = 'Heavy rain';
        roadEl.value = 'Wet';
    } else if (presetName === 'fog_blind') {
        densityEl.value = 'Medium';
        speedEl.value = 70;
        speedVal.textContent = '70 km/h';
        visEl.value = 'Obstructed';
        weatherEl.value = 'Fog';
        roadEl.value = 'Normal';
    } else if (presetName === 'pothole_traffic') {
        densityEl.value = 'High';
        speedEl.value = 45;
        speedVal.textContent = '45 km/h';
        visEl.value = 'Clear';
        weatherEl.value = 'Clear';
        roadEl.value = 'Potholes or other hazards';
    }
    runInteractivePrediction();
}

async function runInteractivePrediction() {
    const density = document.getElementById('calc-density-select')?.value || 'Medium';
    const speed = parseFloat(document.getElementById('calc-speed-slider')?.value || 60);
    const visibility = document.getElementById('calc-visibility-select')?.value || 'Clear';
    const weather = document.getElementById('calc-weather-select')?.value || 'Clear';
    const road = document.getElementById('calc-road-select')?.value || 'Normal';
    const useMl = document.getElementById('calc-ml-toggle')?.checked || false;

    try {
        const res = await fetch('/api/predict', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                density: density,
                speed_kmh: speed,
                visibility: visibility,
                weather: weather,
                road_condition: road,
                use_ml: useMl,
                location_name: 'Unassigned simulation (no monitoring location)'
            })
        });

        const data = await res.json();
        updatePredictionDisplay(data);
    } catch (e) {
        console.error("Prediction calculation failed:", e);
    }
}

function updatePredictionDisplay(data) {
    if (!data) return;

    // Score & Category
    const scoreElem = document.getElementById('calc-score-display');
    if (scoreElem) scoreElem.textContent = `${data.risk_score.toFixed(0)}%`;

    const badgeElem = document.getElementById('calc-level-badge');
    if (badgeElem) {
        badgeElem.textContent = `${data.risk_level} RISK`;
        badgeElem.className = 'risk-level-badge ' + (data.risk_level === 'HIGH' ? 'risk-high' : data.risk_level === 'MEDIUM' ? 'risk-medium' : 'risk-low');
    }

    // Model indicator
    const modelTag = document.getElementById('calc-model-type-tag');
    if (modelTag) {
        modelTag.textContent = data.model_type;
        modelTag.className = data.is_ml ? 'badge-ai' : 'badge-proto';
    }

    // Warnings list
    const warnList = document.getElementById('calc-warnings-list');
    if (warnList) {
        warnList.innerHTML = '';
        (data.warnings || []).forEach(w => {
            const li = document.createElement('li');
            li.textContent = w;
            warnList.appendChild(li);
        });
    }

    // Recommendations list
    const recList = document.getElementById('calc-recommendations-list');
    if (recList) {
        recList.innerHTML = '';
        (data.recommendations || []).forEach(r => {
            const li = document.createElement('li');
            li.textContent = r;
            recList.appendChild(li);
        });
    }

    // Factors table
    const factorTable = document.getElementById('calc-factors-table');
    if (factorTable && data.contributions) {
        factorTable.innerHTML = '';
        for (const [k, v] of Object.entries(data.contributions)) {
            const tr = document.createElement('tr');
            tr.innerHTML = `
                <td style="text-transform:capitalize; color:#cbd5e1; font-weight:600;">${k.replace('_', ' ')}</td>
                <td style="color:#94a3b8;">${v.value}</td>
                <td style="color:#38bdf8; font-weight:600;">${v.weight}</td>
                <td style="font-weight:700; color:${v.risk_contribution > 15 ? '#ef4444' : '#10b981'};">
                    +${v.risk_contribution}%
                </td>
            `;
            factorTable.appendChild(tr);
        }
    }

    // Update Radar Chart
    if (factorRadarChart && data.contributions) {
        const c = data.contributions;
        factorRadarChart.data.datasets[0].data = [
            c.traffic_density ? c.traffic_density.risk_contribution * 2.5 : 20,
            c.vehicle_speed ? c.vehicle_speed.risk_contribution * 2.5 : 20,
            c.road_visibility ? c.road_visibility.risk_contribution * 3.0 : 10,
            c.weather_condition ? c.weather_condition.risk_contribution * 2.5 : 15,
            c.road_condition ? c.road_condition.risk_contribution * 3.0 : 15
        ];
        factorRadarChart.update('none');
    }
}

function initRadarChart() {
    const ctx = document.getElementById('chart-risk-radar');
    if (!ctx) return;

    factorRadarChart = new Chart(ctx, {
        type: 'radar',
        data: {
            labels: ['Density', 'Speed', 'Visibility', 'Weather', 'Road Surface'],
            datasets: [{
                label: 'Relative Risk Contribution',
                data: [30, 45, 20, 30, 25],
                borderColor: '#ef4444',
                backgroundColor: 'rgba(239, 68, 68, 0.2)',
                pointBackgroundColor: '#ef4444',
                borderWidth: 2
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                r: {
                    angleLines: { color: 'rgba(255, 255, 255, 0.1)' },
                    grid: { color: 'rgba(255, 255, 255, 0.08)' },
                    pointLabels: { color: '#cbd5e1', font: { size: 11, weight: '600' } },
                    ticks: { display: false, max: 100 }
                }
            },
            plugins: {
                legend: { display: false }
            }
        }
    });
}
