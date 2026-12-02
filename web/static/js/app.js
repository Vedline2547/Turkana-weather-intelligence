
// ============================================================
// TURKANA WEATHER INTELLIGENCE
// Interactive Dashboard
// ============================================================

const API = {
    status: "/api/status",
    historical: "/api/rainfall/historical",
    forecast: "/api/rainfall/forecast",
    summary: "/api/rainfall/summary",
    boundaries: "/api/boundaries/subcounties"
};

const COLORS = {
    dark: "#0b3764",
    primary: "#1261a0",
    accent: "#36a2e8",
    light: "#eaf4ff",
    grid: "#e8eef5",
    muted: "#718198"
};

const SUBCOUNTIES = [
    "Loima",
    "Turkana Central",
    "Turkana East",
    "Turkana North",
    "Turkana South",
    "Turkana West"
];

let historicalData = [];
let forecastData = [];
let summaryData = [];

let mapLayer = null;
let map = null;

let selectedSubcounty = "All";
let mapMode = "historical";
let selectedForecastMonth = "2026-12-01";


// ============================================================
// API HELPERS
// ============================================================

async function fetchJSON(url) {
    const response = await fetch(url);

    if (!response.ok) {
        throw new Error(`API request failed: ${url}`);
    }

    return response.json();
}


function formatNumber(value) {
    return Number(value).toLocaleString("en-KE", {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
    });
}


function formatMonth(dateString) {
    const date = new Date(`${dateString.substring(0, 7)}-01T00:00:00`);

    return date.toLocaleDateString("en-KE", {
        month: "long",
        year: "numeric"
    });
}


// ============================================================
// FORECAST INSIGHT STYLES
// ============================================================

function injectForecastStyles() {
    if (document.getElementById("forecast-insight-styles")) {
        return;
    }

    const style = document.createElement("style");
    style.id = "forecast-insight-styles";

    style.textContent = `
        .forecast-month-summary {
            padding: 22px;
            margin-bottom: 18px;
            background: #f0f7ff;
            border: 1px solid #d8eaff;
            border-radius: 12px;
        }

        .forecast-insight-heading span {
            color: #1261a0;
            font-size: 11px;
            font-weight: 800;
            letter-spacing: 1.2px;
        }

        .forecast-insight-heading h3 {
            color: #0b3764;
            font-size: 20px;
            margin: 8px 0 14px;
        }

        .forecast-main-statement {
            color: #243b53;
            font-size: 16px;
            line-height: 1.8;
            margin-bottom: 16px;
        }

        .forecast-main-statement strong {
            color: #1261a0;
        }

        .forecast-details {
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 12px;
            margin: 16px 0;
        }

        .forecast-details div {
            background: #ffffff;
            padding: 15px;
            border-radius: 9px;
            display: flex;
            flex-direction: column;
            gap: 6px;
        }

        .forecast-details span {
            color: #718198;
            font-size: 12px;
        }

        .forecast-details strong {
            color: #0b3764;
            font-size: 14px;
        }

        .forecast-details b {
            color: #1261a0;
            font-size: 19px;
        }

        .forecast-secondary-statement {
            color: #52677e;
            font-size: 13px;
            margin: 10px 0;
        }

        .forecast-caveat {
            color: #718198;
            font-size: 11px;
            line-height: 1.6;
            margin-top: 16px;
        }

        @media (max-width: 600px) {
            .forecast-details {
                grid-template-columns: 1fr;
            }
        }
    `;

    document.head.appendChild(style);
}


// ============================================================
// INITIALIZE DASHBOARD
// ============================================================

async function initializeDashboard() {
    try {
        injectForecastStyles();

        const [
            status,
            historical,
            forecast,
            summary,
            boundaries
        ] = await Promise.all([
            fetchJSON(API.status),
            fetchJSON(API.historical),
            fetchJSON(API.forecast),
            fetchJSON(API.summary),
            fetchJSON(API.boundaries)
        ]);

        historicalData = historical;
        forecastData = forecast.records || [];
        summaryData = summary;

        console.log("Dashboard data loaded:", status);

        // Set the first available forecast month
        if (forecastData.length > 0) {
            const months = [
                ...new Set(
                    forecastData.map(
                        item => item.date.substring(0, 10)
                    )
                )
            ].sort();

            selectedForecastMonth = months[0];

            const monthFilter = document.getElementById(
                "forecast-month-filter"
            );

            if (monthFilter) {
                monthFilter.value = selectedForecastMonth;
            }
        }

        initializeMap(boundaries);

        updateDashboard();

        // Sub-county filter
        document
            .getElementById("subcounty-filter")
            .addEventListener("change", event => {
                selectedSubcounty = event.target.value;
                updateDashboard();
            });

        // Map mode filter
        document
            .getElementById("map-mode")
            .addEventListener("change", event => {
                mapMode = event.target.value;
                updateMap();
            });

        // Forecast month filter
        const monthFilter = document.getElementById(
            "forecast-month-filter"
        );

        if (monthFilter) {
            monthFilter.addEventListener("change", event => {
                selectedForecastMonth = event.target.value;

                updateForecastChart();
                updateMap();
            });
        }

    } catch (error) {
        console.error("Dashboard initialization failed:", error);

        document.querySelector(".main-content").insertAdjacentHTML(
            "afterbegin",
            `<div class="forecast-notice">
                <strong>Dashboard data could not be loaded.</strong>
                <p>${error.message}. Check that the Flask backend is running.</p>
            </div>`
        );
    }
}


// ============================================================
// FILTER DATA
// ============================================================

function getHistoricalData() {
    if (selectedSubcounty === "All") {
        return historicalData;
    }

    return historicalData.filter(
        item => item.subcounty === selectedSubcounty
    );
}


function getForecastData() {
    return forecastData.filter(item => {
        const correctMonth =
            item.date.substring(0, 10) === selectedForecastMonth;

        const correctSubcounty =
            selectedSubcounty === "All" ||
            item.subcounty === selectedSubcounty;

        return correctMonth && correctSubcounty;
    });
}


// ============================================================
// DASHBOARD UPDATES
// ============================================================

function updateDashboard() {
    updateKPIs();
    updateHistoricalChart();
    updateComparisonChart();
    updateForecastChart();
    updateMap();
}


// ============================================================
// KPI CARDS
// ============================================================

function updateKPIs() {
    const data = getHistoricalData();

    if (data.length === 0) return;

    const average =
        data.reduce(
            (sum, item) => sum + Number(item.mean_rainfall_mm),
            0
        ) / data.length;

    document.getElementById("average-rainfall").textContent =
        `${formatNumber(average)} mm`;

    const sorted = [...summaryData].sort(
        (a, b) =>
            b.average_monthly_rainfall_mm -
            a.average_monthly_rainfall_mm
    );

    if (selectedSubcounty === "All") {
        document.getElementById("wettest-subcounty").textContent =
            sorted[0]?.subcounty || "Unavailable";

        document.getElementById("driest-subcounty").textContent =
            sorted[sorted.length - 1]?.subcounty || "Unavailable";
    } else {
        document.getElementById("wettest-subcounty").textContent =
            selectedSubcounty;

        document.getElementById("driest-subcounty").textContent =
            selectedSubcounty;
    }
}


// ============================================================
// HISTORICAL RAINFALL CHART
// ============================================================

function updateHistoricalChart() {
    const data = getHistoricalData();

    const grouped = {};

    data.forEach(item => {
        const month = item.date.substring(0, 7);

        if (!grouped[month]) {
            grouped[month] = [];
        }

        grouped[month].push(
            Number(item.mean_rainfall_mm)
        );
    });

    const dates = Object.keys(grouped).sort();

    const values = dates.map(date => {
        const rainfall = grouped[date];

        return rainfall.reduce(
            (sum, value) => sum + value,
            0
        ) / rainfall.length;
    });

    const trace = {
        x: dates,
        y: values,
        type: "scatter",
        mode: "lines",
        name: "Historical rainfall",
        line: {
            color: COLORS.primary,
            width: 2
        },
        fill: "tozeroy",
        fillcolor: "rgba(54,162,232,0.10)",
        hovertemplate:
            "%{x}<br>Rainfall: %{y:.2f} mm<extra></extra>"
    };

    const layout = {
        height: 380,
        margin: {
            l: 65,
            r: 25,
            t: 25,
            b: 55
        },
        paper_bgcolor: "#ffffff",
        plot_bgcolor: "#ffffff",
        font: {
            family: "Inter, sans-serif",
            color: COLORS.muted,
            size: 11
        },
        xaxis: {
            title: "Year",
            gridcolor: COLORS.grid,
            showline: false
        },
        yaxis: {
            title: "Rainfall (mm)",
            gridcolor: COLORS.grid,
            rangemode: "tozero"
        },
        showlegend: false
    };

    Plotly.react(
        "historical-chart",
        [trace],
        layout,
        { responsive: true, displayModeBar: false }
    );
}


// ============================================================
// SUB-COUNTY COMPARISON
// ============================================================

function updateComparisonChart() {
    const data = selectedSubcounty === "All"
        ? summaryData
        : summaryData.filter(
            item => item.subcounty === selectedSubcounty
        );

    const sorted = [...data].sort(
        (a, b) =>
            a.average_monthly_rainfall_mm -
            b.average_monthly_rainfall_mm
    );

    const trace = {
        x: sorted.map(
            item => item.average_monthly_rainfall_mm
        ),
        y: sorted.map(
            item => item.subcounty
        ),
        type: "bar",
        orientation: "h",
        marker: {
            color: COLORS.accent,
            line: {
                color: COLORS.primary,
                width: 1
            }
        },
        hovertemplate:
            "%{y}<br>Average: %{x:.2f} mm<extra></extra>"
    };

    const layout = {
        height: 380,
        margin: {
            l: 150,
            r: 35,
            t: 25,
            b: 55
        },
        paper_bgcolor: "#ffffff",
        plot_bgcolor: "#ffffff",
        font: {
            family: "Inter, sans-serif",
            color: COLORS.muted,
            size: 11
        },
        xaxis: {
            title: "Average monthly rainfall (mm)",
            gridcolor: COLORS.grid,
            rangemode: "tozero"
        },
        yaxis: {
            automargin: true
        }
    };

    Plotly.react(
        "comparison-chart",
        [trace],
        layout,
        { responsive: true, displayModeBar: false }
    );
}


// ============================================================
// MONTHLY FORECAST INSIGHT AND CHART
// ============================================================

function updateForecastChart() {
    const allMonthData = forecastData.filter(
        item =>
            item.date.substring(0, 10) === selectedForecastMonth
    );

    const displayedData = getForecastData();

    const summaryElement = document.getElementById(
        "forecast-month-summary"
    );

    const monthName = formatMonth(selectedForecastMonth);

    if (allMonthData.length === 0) {
        if (summaryElement) {
            summaryElement.innerHTML = `
                <h3>${monthName} Forecast</h3>
                <p>No forecast data is available for this month.</p>
            `;
        }

        Plotly.react("forecast-chart", [], {
            height: 350
        });

        return;
    }

    // Sort all six sub-counties
    const sortedAll = [...allMonthData].sort(
        (a, b) =>
            Number(a.predicted_rainfall_mm) -
            Number(b.predicted_rainfall_mm)
    );

    const wettest = sortedAll[sortedAll.length - 1];
    const driest = sortedAll[0];

    // Simple average of the six sub-county estimates
    const countyAverage =
        allMonthData.reduce(
            (sum, item) =>
                sum + Number(item.predicted_rainfall_mm),
            0
        ) / allMonthData.length;

    let forecastStatement = "";

    if (selectedSubcounty === "All") {
        forecastStatement = `
            <p class="forecast-main-statement">
                For <strong>${monthName}</strong>, the forecasted
                average rainfall across the six Turkana sub-counties
                is <strong>${formatNumber(countyAverage)} mm</strong>.
            </p>

            <div class="forecast-details">
                <div>
                    <span>Highest forecast</span>
                    <strong>${wettest.subcounty}</strong>
                    <b>${formatNumber(wettest.predicted_rainfall_mm)} mm</b>
                </div>

                <div>
                    <span>Lowest forecast</span>
                    <strong>${driest.subcounty}</strong>
                    <b>${formatNumber(driest.predicted_rainfall_mm)} mm</b>
                </div>
            </div>
        `;
    } else {
        const selectedRecord = allMonthData.find(
            item => item.subcounty === selectedSubcounty
        );

        if (selectedRecord) {
            forecastStatement = `
                <p class="forecast-main-statement">
                    For <strong>${monthName}</strong>, the forecasted
                    rainfall for <strong>${selectedSubcounty}</strong>
                    is <strong>${formatNumber(selectedRecord.predicted_rainfall_mm)} mm</strong>.
                </p>

                <p class="forecast-secondary-statement">
                    The average of the six sub-county estimates for
                    Turkana is ${formatNumber(countyAverage)} mm.
                </p>
            `;
        } else {
            forecastStatement = `
                <p>No forecast is available for ${selectedSubcounty}.</p>
            `;
        }
    }

    if (summaryElement) {
        summaryElement.innerHTML = `
            <div class="forecast-insight-heading">
                <span>MONTHLY RAINFALL OUTLOOK</span>
                <h3>${monthName} Forecast</h3>
            </div>

            ${forecastStatement}

            <p class="forecast-caveat">
                These are climatological estimates based on historical
                CHIRPS rainfall patterns. They are not guaranteed
                future rainfall amounts.
            </p>
        `;
    }

    // Chart for the selected month
    const sorted = [...displayedData].sort(
        (a, b) =>
            Number(a.predicted_rainfall_mm) -
            Number(b.predicted_rainfall_mm)
    );

    const trace = {
        x: sorted.map(
            item => Number(item.predicted_rainfall_mm)
        ),
        y: sorted.map(item => item.subcounty),
        type: "bar",
        orientation: "h",
        marker: {
            color: COLORS.accent,
            line: {
                color: COLORS.primary,
                width: 1
            }
        },
        hovertemplate:
            "%{y}<br>Forecast: %{x:.2f} mm<extra></extra>"
    };

    const layout = {
        height: 400,
        margin: {
            l: 150,
            r: 35,
            t: 30,
            b: 55
        },
        paper_bgcolor: "#ffffff",
        plot_bgcolor: "#ffffff",
        font: {
            family: "Inter, sans-serif",
            color: COLORS.muted,
            size: 11
        },
        xaxis: {
            title: "Forecasted rainfall (mm)",
            gridcolor: COLORS.grid,
            rangemode: "tozero"
        },
        yaxis: {
            automargin: true
        },
        showlegend: false
    };

    Plotly.react(
        "forecast-chart",
        [trace],
        layout,
        { responsive: true, displayModeBar: false }
    );
}


// ============================================================
// MAP INITIALIZATION
// ============================================================

function initializeMap(boundaries) {
    map = L.map("turkana-map", {
        zoomControl: true
    });

    L.tileLayer(
        "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",
        {
            attribution:
                '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
            maxZoom: 18
        }
    ).addTo(map);

    mapLayer = L.geoJSON(
        boundaries,
        {
            style: feature => getMapStyle(feature),

            onEachFeature: (feature, layer) => {
                const properties = feature.properties;

                const name =
                    properties.adm2_name ||
                    properties.subcounty ||
                    properties.name;

                layer.bindTooltip(
                    name || "Turkana sub-county",
                    {
                        sticky: true
                    }
                );

                layer.on("click", () => {
                    if (!name) return;

                    const filter = document.getElementById(
                        "subcounty-filter"
                    );

                    if (SUBCOUNTIES.includes(name)) {
                        filter.value = name;
                        selectedSubcounty = name;
                        updateDashboard();
                    }
                });
            }
        }
    ).addTo(map);

    const bounds = mapLayer.getBounds();

    if (bounds.isValid()) {
        map.fitBounds(bounds, {
            padding: [20, 20]
        });
    }

    updateMap();
}


// ============================================================
// MAP DATA
// ============================================================

function getMapValues() {
    let data;

    if (mapMode === "historical") {
        data = historicalData;
    } else {
        data = forecastData.filter(
            item =>
                item.date.substring(0, 10) === selectedForecastMonth
        );
    }

    const valueField = mapMode === "historical"
        ? "mean_rainfall_mm"
        : "predicted_rainfall_mm";

    const grouped = {};

    data.forEach(item => {
        if (!grouped[item.subcounty]) {
            grouped[item.subcounty] = [];
        }

        grouped[item.subcounty].push(
            Number(item[valueField])
        );
    });

    const averages = {};

    Object.entries(grouped).forEach(
        ([name, values]) => {
            averages[name] = values.reduce(
                (sum, value) => sum + value,
                0
            ) / values.length;
        }
    );

    return averages;
}


// ============================================================
// MAP COLORS
// ============================================================

function getMapColor(value) {
    if (value < 10) return "#e7f3ff";
    if (value < 20) return "#b9dcf5";
    if (value < 30) return "#80b8e3";
    if (value < 40) return "#438fcb";
    if (value < 50) return "#1769ad";

    return "#07539a";
}


function getMapStyle(feature) {
    const values = getMapValues();

    const name =
        feature.properties.adm2_name ||
        feature.properties.subcounty ||
        feature.properties.name;

    const value = values[name];

    const selected =
        selectedSubcounty === "All" ||
        selectedSubcounty === name;

    return {
        fillColor: getMapColor(value ?? 0),
        weight: selected ? 2 : 1,
        opacity: 1,
        color: "#ffffff",
        fillOpacity: selected ? 0.85 : 0.25
    };
}


// ============================================================
// UPDATE MAP
// ============================================================

function updateMap() {
    if (!mapLayer) return;

    const values = getMapValues();
    const monthName = formatMonth(selectedForecastMonth);

    mapLayer.eachLayer(layer => {
        const name =
            layer.feature.properties.adm2_name ||
            layer.feature.properties.subcounty ||
            layer.feature.properties.name;

        const value = values[name];

        layer.setStyle(
            getMapStyle(layer.feature)
        );

        layer.unbindPopup();

        layer.bindPopup(`
            <div style="font-family:Inter,sans-serif;min-width:170px">
                <strong style="color:#0b3764;font-size:14px">
                    ${name || "Sub-county"}
                </strong>

                <hr style="border:0;border-top:1px solid #e4ebf3;margin:9px 0">

                <span style="color:#718198;font-size:11px">
                    ${mapMode === "historical"
                        ? "Historical average rainfall"
                        : `${monthName} forecast rainfall`}
                </span>

                <h3 style="color:#1261a0;margin-top:6px">
                    ${value === undefined
                        ? "Unavailable"
                        : formatNumber(value) + " mm"}
                </h3>

                <span style="color:#718198;font-size:10px">
                    ${mapMode === "historical"
                        ? "January 1981 – October 2026"
                        : "Climatological estimate"}
                </span>
            </div>
        `);
    });
}


// ============================================================
// START APPLICATION
// ============================================================

document.addEventListener(
    "DOMContentLoaded",
    initializeDashboard
);
