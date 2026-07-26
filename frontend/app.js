// Global State
let socket = null;
let currentBedId = 3;
let bedDataStore = {};

let vitalsChart = null;
let shapChart = null;
let twinForecastChart = null;
let twinShapChart = null;

const vitalsHistory = {
    1: seedInitialHistory(124, 78, 74, 98.2, 36.6),
    2: seedInitialHistory(132, 82, 78, 97.8, 36.7),
    3: seedInitialHistory(116, 70, 92, 96.0, 36.8),
    4: seedInitialHistory(122, 76, 72, 98.6, 36.5)
};

function seedInitialHistory(baseSbp, baseDbp, baseHr, baseSpo2, baseTemp) {
    const labels = [];
    const sbp = [];
    const dbp = [];
    const hr = [];
    const spo2 = [];
    const temp = [];

    const now = new Date();
    for (let i = 15; i >= 0; i--) {
        const time = new Date(now.getTime() - i * 4000);
        labels.push(time.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }));

        const wave = Math.sin((15 - i) * 0.3) * 2;
        const noise = (Math.random() - 0.5) * 1.5;

        sbp.push(Math.round(baseSbp + wave + noise * 1.2));
        dbp.push(Math.round(baseDbp + wave * 0.6 + noise * 0.8));
        hr.push(Math.round(baseHr - wave + noise));
        spo2.push(parseFloat((baseSpo2 + noise * 0.1).toFixed(1)));
        temp.push(parseFloat((baseTemp + noise * 0.01).toFixed(2)));
    }

    return { labels, sbp, dbp, hr, spo2, temp };
}

document.addEventListener("DOMContentLoaded", () => {
    lucide.createIcons();
    initCharts();
    updateActiveBedDetailView();
    loadFluidLog();
    loadMedications();
    loadNotifications();
    connectWebSocket();
});

function switchTab(tabId, btnElement) {
    document.querySelectorAll(".nav-btn").forEach(btn => btn.classList.remove("active"));
    document.querySelectorAll(".tab-pane").forEach(pane => pane.classList.remove("active"));

    if (btnElement) btnElement.classList.add("active");
    const selectedPane = document.getElementById(`tab-${tabId}`);
    if (selectedPane) {
        selectedPane.classList.add("active");
    }

    lucide.createIcons();

    if (tabId === "doctor" && vitalsChart && shapChart) {
        setTimeout(() => {
            vitalsChart.resize();
            shapChart.resize();
            updateActiveBedDetailView();
        }, 100);
    } else if (tabId === "digital-twin" && twinForecastChart && twinShapChart) {
        setTimeout(() => {
            twinForecastChart.resize();
            twinShapChart.resize();
            updateDigitalTwinSimulation();
        }, 100);
    }
}

function connectWebSocket() {
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const wsUrl = `${protocol}//${window.location.host}/ws/telemetry`;

    socket = new WebSocket(wsUrl);

    socket.onopen = () => {
        console.log("Connected to Dialysis Telemetry & AI WebSocket stream.");
        document.querySelector(".status-indicator").classList.add("live");
    };

    socket.onmessage = (event) => {
        try {
            const data = JSON.parse(event.data);
            if (data.type === "TELEMETRY_UPDATE") {
                handleTelemetryUpdate(data);
            }
        } catch (e) {
            console.error("Error parsing WS telemetry data:", e);
        }
    };

    socket.onclose = () => {
        console.warn("WebSocket connection closed. Retrying in 3 seconds...");
        document.querySelector(".status-indicator").classList.remove("live");
        setTimeout(connectWebSocket, 3000);
    };
}

function handleTelemetryUpdate(data) {
    document.getElementById("last-update").innerText = `Updated ${new Date().toLocaleTimeString()}`;
    document.getElementById("global-alert-count").innerText = data.active_alerts_count;

    const bedsContainer = document.getElementById("beds-container");
    bedsContainer.innerHTML = "";

    data.beds.forEach(bed => {
        bedDataStore[bed.bed_number] = bed;

        const hist = vitalsHistory[bed.bed_number];
        const timeLabel = new Date(bed.telemetry.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });

        hist.labels.push(timeLabel);
        hist.hr.push(bed.telemetry.heart_rate);
        hist.sbp.push(bed.telemetry.systolic_bp);
        hist.dbp.push(bed.telemetry.diastolic_bp);
        hist.spo2.push(bed.telemetry.spo2);
        hist.temp.push(bed.telemetry.temperature);

        if (hist.labels.length > 20) {
            hist.labels.shift();
            hist.hr.shift();
            hist.sbp.shift();
            hist.dbp.shift();
            hist.spo2.shift();
            hist.temp.shift();
        }

        const isSelected = bed.bed_number === currentBedId;
        const tierClass = `risk-${bed.prediction.risk_tier.toLowerCase()}`;

        const cardHtml = `
            <div class="bed-card ${isSelected ? 'selected' : ''}" onclick="selectBed(${bed.bed_number})">
                <div class="bed-header">
                    <div>
                        <div class="bed-title">Bed ${bed.bed_number}</div>
                        <div class="bed-patient-name">${bed.patient_name}</div>
                    </div>
                    <span class="risk-pill ${tierClass}">${bed.prediction.risk_score}% Risk</span>
                </div>
                <div class="bed-vitals-mini">
                    <div class="vital-tag"><span>BP:</span> <strong>${bed.telemetry.systolic_bp}/${bed.telemetry.diastolic_bp}</strong></div>
                    <div class="vital-tag"><span>HR:</span> <strong>${bed.telemetry.heart_rate} BPM</strong></div>
                    <div class="vital-tag"><span>SpO₂:</span> <strong>${bed.telemetry.spo2}%</strong></div>
                    <div class="vital-tag"><span>Temp:</span> <strong>${bed.telemetry.temperature}°C</strong></div>
                </div>
            </div>
        `;
        bedsContainer.insertAdjacentHTML("beforeend", cardHtml);
    });

    updateActiveBedDetailView();
}

function selectBed(bedId) {
    currentBedId = bedId;
    updateActiveBedDetailView();

    document.querySelectorAll(".bed-card").forEach((card, idx) => {
        if (idx + 1 === bedId) {
            card.classList.add("selected");
        } else {
            card.classList.remove("selected");
        }
    });
}

function updateActiveBedDetailView() {
    const bed = bedDataStore[currentBedId];
    
    if (bed) {
        document.getElementById("active-avatar").innerText = `B${bed.bed_number}`;
        document.getElementById("active-name").innerText = `${bed.patient_name} (Bed ${bed.bed_number})`;

        const pred = bed.prediction;
        const scoreElem = document.getElementById("active-risk-score");
        scoreElem.innerText = `${pred.risk_score}%`;
        scoreElem.style.color = pred.risk_color;

        const tagElem = document.getElementById("active-risk-tier");
        tagElem.innerText = `${pred.risk_tier.toUpperCase()} RISK`;
        tagElem.className = `risk-tier-tag ${pred.risk_tier.toLowerCase()}`;

        // Patient Portal Health Score Update
        if (pred.health_score) {
            document.getElementById("app-health-score").innerText = `${pred.health_score} / 100`;
            document.getElementById("app-score-fill").style.width = `${pred.health_score}%`;
            document.getElementById("app-health-status").innerText = pred.health_status;
        }

        // Multi-Horizon Risk Matrix
        const horizon = pred.multi_horizon || {};
        updateHorizonBox("30m", horizon["30m"] || pred.risk_score);
        updateHorizonBox("1h", horizon["1h"] || Math.min(100, pred.risk_score + 5));
        updateHorizonBox("6h", horizon["6h"] || Math.min(100, pred.risk_score + 15));
        updateHorizonBox("12h", horizon["12h"] || Math.min(100, pred.risk_score + 30));
        updateHorizonBox("24h", horizon["24h"] || Math.min(100, pred.risk_score + 45));

        // Quick Stat Cards
        document.getElementById("stat-bp").innerText = `${bed.telemetry.systolic_bp} / ${bed.telemetry.diastolic_bp}`;
        document.getElementById("stat-hr").innerText = `${bed.telemetry.heart_rate} BPM`;
        document.getElementById("stat-spo2").innerText = `${bed.telemetry.spo2}%`;
        document.getElementById("stat-temp").innerText = `${bed.telemetry.temperature}°C`;

        // SHAP XAI Chart
        const drivers = pred.top_drivers || [];
        if (shapChart) {
            if (drivers.length > 0) {
                shapChart.data.labels = drivers.map(d => d.label);
                shapChart.data.datasets[0].data = drivers.map(d => d.contribution);
                shapChart.data.datasets[0].backgroundColor = drivers.map(d => d.direction === "risk_increase" ? "rgba(239, 68, 68, 0.85)" : "rgba(16, 185, 129, 0.85)");
            }
            shapChart.update();
        }

        // Alert Banner
        const alertBanner = document.getElementById("alert-banner");
        if (bed.alert && pred.risk_score > 60) {
            alertBanner.style.display = "flex";
            document.getElementById("alert-title").innerText = `${bed.alert.alert_type} (${pred.risk_score}% Emergency Risk)`;
            document.getElementById("alert-message").innerText = bed.alert.message;

            const actionsList = document.getElementById("alert-actions-list");
            actionsList.innerHTML = "";
            bed.alert.recommended_actions.forEach(action => {
                actionsList.insertAdjacentHTML("beforeend", `<li>${action}</li>`);
            });
        } else {
            alertBanner.style.display = "none";
        }
    }

    const hist = vitalsHistory[currentBedId];
    if (vitalsChart && hist) {
        vitalsChart.data.labels = hist.labels;
        vitalsChart.data.datasets[0].data = hist.sbp;
        vitalsChart.data.datasets[1].data = hist.dbp;
        vitalsChart.data.datasets[2].data = hist.hr;
        vitalsChart.data.datasets[3].data = hist.spo2;
        vitalsChart.update();
    }
}

function updateHorizonBox(timeKey, val) {
    const scoreElem = document.getElementById(`horizon-${timeKey}`);
    const tagElem = document.getElementById(`horizon-tag-${timeKey}`);
    if (scoreElem && tagElem) {
        scoreElem.innerText = `${val}%`;
        if (val > 80) {
            tagElem.innerText = "Critical";
            tagElem.className = "horizon-status critical";
        } else if (val > 60) {
            tagElem.innerText = "High";
            tagElem.className = "horizon-status high";
        } else if (val > 30) {
            tagElem.innerText = "Moderate";
            tagElem.className = "horizon-status mod";
        } else {
            tagElem.innerText = "Low";
            tagElem.className = "horizon-status low";
        }
    }
}

// DIGITAL TWIN SIMULATION API CALL (FIXED & DYNAMIC)
async function updateDigitalTwinSimulation() {
    const ufRate = parseFloat(document.getElementById("slider-uf").value);
    const fluidRest = parseFloat(document.getElementById("slider-fluid").value);
    const schedule = document.getElementById("check-dialysis").checked;

    document.getElementById("val-uf").innerText = `${ufRate} mL/h`;
    document.getElementById("val-fluid").innerText = `${fluidRest} L`;

    try {
        const response = await fetch("/api/digital-twin/simulate", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                bed_number: currentBedId,
                uf_rate_mlh: ufRate,
                fluid_restriction_l: fluidRest,
                schedule_dialysis: schedule
            })
        });

        const data = await response.json();
        if (data.status === "success") {
            const outcome = data.simulated_outcome;
            document.getElementById("twin-base-risk").innerText = `${outcome.baseline_risk_score}%`;
            document.getElementById("twin-sim-risk").innerText = `${outcome.simulated_risk_score}%`;
            document.getElementById("twin-delta-text").innerText = `↓ ${outcome.risk_reduction_pct}% Risk Reduction`;

            // Update Twin Forecast Chart
            if (twinForecastChart && outcome.simulated_vitals_forecast) {
                twinForecastChart.data.labels = outcome.simulated_vitals_forecast.map(f => f.hour);
                twinForecastChart.data.datasets[0].data = outcome.simulated_vitals_forecast.map(f => f.simulated_risk);
                twinForecastChart.data.datasets[1].data = outcome.simulated_vitals_forecast.map(f => f.simulated_sbp);
                twinForecastChart.update();
            }

            // Update Twin SHAP Comparison Chart
            if (twinShapChart && outcome.simulated_top_drivers) {
                const drivers = outcome.simulated_top_drivers;
                twinShapChart.data.labels = drivers.map(d => d.label);
                twinShapChart.data.datasets[0].data = drivers.map(d => d.contribution);
                twinShapChart.update();
            }

            // Update Recommendations List
            const recList = document.getElementById("twin-recommendations-list");
            if (recList && outcome.simulated_recommendations) {
                recList.innerHTML = "";
                outcome.simulated_recommendations.forEach(rec => {
                    recList.insertAdjacentHTML("beforeend", `<li>${rec}</li>`);
                });
            }
        }
    } catch (e) {
        console.error("Digital Twin API error:", e);
    }
}

// PATIENT COMPANION PORTAL LOGIC
async function loadFluidLog() {
    try {
        const response = await fetch("/api/patient/fluid-log");
        const data = await response.json();
        
        document.getElementById("app-fluid-tag").innerText = `${data.consumed_l}L / ${data.allowed_l}L`;
        document.getElementById("app-fluid-fill").style.width = `${Math.min(100, data.pct_used)}%`;
    } catch (e) {
        console.error("Fluid log error:", e);
    }
}

async function logFluidIntake(item, amount_ml) {
    try {
        const response = await fetch("/api/patient/fluid-log", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ item, amount_ml })
        });
        const data = await response.json();
        
        document.getElementById("app-fluid-tag").innerText = `${data.consumed_l}L / 1.2L`;
        document.getElementById("app-fluid-fill").style.width = `${Math.min(100, data.pct_used)}%`;
    } catch (e) {
        console.error("Add fluid log error:", e);
    }
}

async function loadMedications() {
    try {
        const response = await fetch("/api/patient/medications");
        const meds = await response.json();

        const container = document.getElementById("meds-list-container");
        container.innerHTML = "";

        meds.forEach(med => {
            const statusClass = med.status === "Completed" ? "completed" : "pending";
            container.insertAdjacentHTML("beforeend", `
                <div class="med-item">
                    <div class="med-info">
                        <strong>${med.name} (${med.dose})</strong>
                        <span>Time: ${med.time}</span>
                    </div>
                    <span class="med-status-tag ${statusClass}" onclick="toggleMedStatus('${med.id}', '${med.status}')">${med.status}</span>
                </div>
            `);
        });
    } catch (e) {
        console.error("Load meds error:", e);
    }
}

async function toggleMedStatus(medId, currentStatus) {
    const nextStatus = currentStatus === "Completed" ? "Pending" : "Completed";
    try {
        await fetch("/api/patient/medications/status", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ id: medId, status: nextStatus })
        });
        loadMedications();
    } catch (e) {
        console.error("Toggle med status error:", e);
    }
}

// AI CHATBOT LOGIC
function openChatbotModal() {
    document.getElementById("chatbot-modal").style.display = "flex";
}

function closeChatbotModal() {
    document.getElementById("chatbot-modal").style.display = "none";
}

async function sendChatMessage() {
    const input = document.getElementById("chat-input-text");
    const query = input.value.trim();
    if (!query) return;

    const messagesBox = document.getElementById("chat-messages-container");
    messagesBox.insertAdjacentHTML("beforeend", `<div class="chat-bubble user">${query}</div>`);
    input.value = "";
    messagesBox.scrollTop = messagesBox.scrollHeight;

    try {
        const response = await fetch("/api/patient/chatbot", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ query })
        });
        const data = await response.json();

        messagesBox.insertAdjacentHTML("beforeend", `<div class="chat-bubble bot">${data.response}</div>`);
        messagesBox.scrollTop = messagesBox.scrollHeight;
    } catch (e) {
        console.error("Chatbot API error:", e);
    }
}

// EMERGENCY SOS ALARM MODAL
function triggerEmergencySOSModal() {
    document.getElementById("sos-modal").style.display = "flex";
}

function closeSOSModal() {
    document.getElementById("sos-modal").style.display = "none";
}

async function confirmSOSDispatch() {
    try {
        const response = await fetch("/api/patient/emergency-sos", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ patient_name: "James Wilson" })
        });
        const data = await response.json();
        alert(data.message);
        closeSOSModal();
        loadNotifications();
    } catch (e) {
        console.error("SOS dispatch error:", e);
    }
}

// NOTIFICATION CENTER LOGIC
function toggleNotificationCenter() {
    const notifBox = document.getElementById("notification-center");
    notifBox.style.display = notifBox.style.display === "none" ? "block" : "none";
}

async function loadNotifications() {
    try {
        const response = await fetch("/api/notifications");
        const notifications = await response.json();

        const container = document.getElementById("notif-list-container");
        container.innerHTML = "";

        notifications.forEach(n => {
            container.insertAdjacentHTML("beforeend", `
                <div class="notif-item">
                    <h4>${n.title}</h4>
                    <p>${n.message}</p>
                    <span>${n.time}</span>
                </div>
            `);
        });
    } catch (e) {
        console.error("Notifications error:", e);
    }
}

// INITIALIZE CHARTS
function initCharts() {
    const vitalsCanvas = document.getElementById("vitalsChart");
    if (vitalsCanvas) {
        const vitalsCtx = vitalsCanvas.getContext("2d");
        const sbpGradient = vitalsCtx.createLinearGradient(0, 0, 0, 300);
        sbpGradient.addColorStop(0, 'rgba(56, 189, 248, 0.30)');
        sbpGradient.addColorStop(1, 'rgba(56, 189, 248, 0.0)');

        const hrGradient = vitalsCtx.createLinearGradient(0, 0, 0, 300);
        hrGradient.addColorStop(0, 'rgba(244, 63, 94, 0.30)');
        hrGradient.addColorStop(1, 'rgba(244, 63, 94, 0.0)');

        const hist = vitalsHistory[currentBedId];

        vitalsChart = new Chart(vitalsCtx, {
            type: 'line',
            data: {
                labels: hist.labels,
                datasets: [
                    { label: 'Systolic BP (mmHg)', borderColor: '#38BDF8', backgroundColor: sbpGradient, fill: true, data: hist.sbp, tension: 0.35, borderWidth: 2.5, pointRadius: 3, yAxisID: 'yBP' },
                    { label: 'Diastolic BP (mmHg)', borderColor: '#818CF8', borderDash: [4, 4], fill: false, data: hist.dbp, tension: 0.35, borderWidth: 2, pointRadius: 2, yAxisID: 'yBP' },
                    { label: 'Heart Rate (BPM)', borderColor: '#F43F5E', backgroundColor: hrGradient, fill: true, data: hist.hr, tension: 0.35, borderWidth: 2.5, pointRadius: 3, yAxisID: 'yHR' },
                    { label: 'SpO₂ (%)', borderColor: '#10B981', data: hist.spo2, tension: 0.35, borderWidth: 2, pointRadius: 2, yAxisID: 'ySpO2' }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                interaction: { mode: 'index', intersect: false },
                scales: {
                    x: { ticks: { color: '#9CA3AF', font: { family: 'Inter', size: 11 } }, grid: { color: 'rgba(255, 255, 255, 0.04)' } },
                    yBP: { type: 'linear', display: true, position: 'left', suggestedMin: 50, suggestedMax: 180, title: { display: true, text: 'BP (mmHg)', color: '#38BDF8' }, ticks: { color: '#38BDF8' } },
                    yHR: { type: 'linear', display: true, position: 'right', suggestedMin: 40, suggestedMax: 160, title: { display: true, text: 'HR (BPM)', color: '#F43F5E' }, ticks: { color: '#F43F5E' }, grid: { display: false } },
                    ySpO2: { type: 'linear', display: false, suggestedMin: 70, suggestedMax: 100 }
                },
                plugins: { legend: { position: 'top', labels: { color: '#F3F4F6', usePointStyle: true } } }
            }
        });
    }

    const shapCanvas = document.getElementById("shapChart");
    if (shapCanvas) {
        const shapCtx = shapCanvas.getContext("2d");
        shapChart = new Chart(shapCtx, {
            type: 'bar',
            data: {
                labels: ["Interdialytic Weight Gain (IDWG)", "Blood Pressure Drop Rate", "Heart Rate Acceleration", "Lung Congestion Score", "Serum Potassium Level"],
                datasets: [{ label: 'SHAP Contribution %', data: [38.5, 25.0, 18.2, 11.8, 6.5], backgroundColor: 'rgba(239, 68, 68, 0.85)', borderRadius: 6, barThickness: 18 }]
            },
            options: {
                indexAxis: 'y',
                responsive: true,
                maintainAspectRatio: false,
                scales: { x: { ticks: { color: '#9CA3AF' }, min: 0, max: 100 }, y: { ticks: { color: '#F3F4F6', font: { size: 11 } } } },
                plugins: { legend: { display: false } }
            }
        });
    }

    // Digital Twin Forecast Chart
    const twinForecastCanvas = document.getElementById("twinForecastChart");
    if (twinForecastCanvas) {
        const twinForecastCtx = twinForecastCanvas.getContext("2d");
        twinForecastChart = new Chart(twinForecastCtx, {
            type: 'line',
            data: {
                labels: ["+0h", "+2h", "+4h", "+6h", "+8h", "+10h", "+12h"],
                datasets: [
                    { label: 'Simulated Risk Score (%)', borderColor: '#10B981', backgroundColor: 'rgba(16, 185, 129, 0.15)', fill: true, data: [88, 68, 48, 32, 24, 18, 14], tension: 0.35, borderWidth: 2.5 },
                    { label: 'Simulated Systolic BP (mmHg)', borderColor: '#38BDF8', data: [115, 112, 110, 108, 106, 105, 104], tension: 0.35, borderWidth: 2 }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: { x: { ticks: { color: '#9CA3AF' } }, y: { ticks: { color: '#10B981' }, suggestedMin: 0, suggestedMax: 100 } },
                plugins: { legend: { position: 'top', labels: { color: '#F3F4F6' } } }
            }
        });
    }

    // Digital Twin SHAP Recalculation Chart
    const twinShapCanvas = document.getElementById("twinShapChart");
    if (twinShapCanvas) {
        const twinShapCtx = twinShapCanvas.getContext("2d");
        twinShapChart = new Chart(twinShapCtx, {
            type: 'bar',
            data: {
                labels: ["Interdialytic Weight Gain (IDWG)", "Blood Pressure Drop Rate", "Heart Rate Acceleration", "Lung Congestion Score", "Serum Potassium Level"],
                datasets: [{ label: 'Post-Treatment Impact %', data: [14.2, 8.5, 6.0, 4.2, 3.0], backgroundColor: 'rgba(16, 185, 129, 0.85)', borderRadius: 6, barThickness: 18 }]
            },
            options: {
                indexAxis: 'y',
                responsive: true,
                maintainAspectRatio: false,
                scales: { x: { ticks: { color: '#9CA3AF' }, min: 0, max: 100 }, y: { ticks: { color: '#F3F4F6', font: { size: 11 } } } },
                plugins: { legend: { display: false } }
            }
        });
    }
}

async function triggerQuickScenario(scenarioName) {
    try {
        const response = await fetch("/api/simulate", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ bed_number: currentBedId, scenario: scenarioName })
        });
        await response.json();
    } catch (e) {
        console.error("Error triggering scenario:", e);
    }
}
