// Point to your Flask backend URL if serving frontend separately (e.g., 'http://127.0.0.1:5000')
const API_BASE = "";

const SECTION_TITLES = {
  overview: "Overview & NumPy Statistics",
  charts: "Matplotlib Visualizations",
  crosscheck: "10-Day Data Crosscheck",
  validation: "CSV Validation & Error Logs",
};

// Realistic fallback data modeled on the UCI Bike Sharing dataset
const MOCK_DATA = {
  summary: {
    total_rentals: 3292679,
    daily_avg: 4504.3,
    peak_hour: "17:00",
    registered_pct: 81.2,
    stats: [
      { metric: "Daily Rentals (cnt)", mean: 4504.35, std: 1937.21, min: 22, max: 8714 },
      { metric: "Hourly Rentals (cnt)", mean: 189.46, std: 181.39, min: 1, max: 977 },
      { metric: "Casual Users (daily)", mean: 848.18, std: 686.62, min: 2, max: 3410 },
      { metric: "Registered Users (daily)", mean: 3656.17, std: 1560.26, min: 20, max: 6946 },
      { metric: "Normalized Temp (temp)", mean: 0.50, std: 0.18, min: 0.06, max: 0.86 },
    ],
  },
  charts: [
    {
      title: "Hourly Rental Demand Profile",
      description: "Average bike rentals across 24 hours comparing working days vs. weekends.",
      url: "/outputs/hourly_trend.png",
    },
    {
      title: "Seasonal & Monthly Distribution",
      description: "Monthly total rentals segmented across Spring, Summer, Fall, and Winter.",
      url: "/outputs/seasonal_trend.png",
    },
    {
      title: "Weather Condition Impact",
      description: "Rental volume comparison across clear, misty, and light snow/rain conditions.",
      url: "/outputs/weather_impact.png",
    },
    {
      title: "Casual vs. Registered Riders",
      description: "Proportion and trend comparison between casual riders and registered members.",
      url: "/outputs/user_type_comparison.png",
    },
  ],
  crosscheck: [
    { date: "2011-01-01", hour_sum: 985, day_total: 985, diff: 0, match: true },
    { date: "2011-03-15", hour_sum: 2046, day_total: 2046, diff: 0, match: true },
    { date: "2011-06-10", hour_sum: 4844, day_total: 4844, diff: 0, match: true },
    { date: "2011-09-20", hour_sum: 4484, day_total: 4484, diff: 0, match: true },
    { date: "2011-12-05", hour_sum: 3940, day_total: 3940, diff: 0, match: true },
    { date: "2012-02-14", hour_sum: 3422, day_total: 3422, diff: 0, match: true },
    { date: "2012-05-01", hour_sum: 5740, day_total: 5740, diff: 0, match: true },
    { date: "2012-07-04", hour_sum: 7403, day_total: 7403, diff: 0, match: true },
    { date: "2012-10-29", hour_sum: 22, day_total: 22, diff: 0, match: true },
    { date: "2012-12-31", hour_sum: 2729, day_total: 2729, diff: 0, match: true },
  ],
  validation: {
    total_rows: 18110,
    valid_rows: 18107,
    error_rows: 3,
    logs: [
      { level: "ERROR", message: "[hour.csv | Row 412] Missing value in column 'hum' — skipped." },
      { level: "ERROR", message: "[hour.csv | Row 2891] Negative count detected: cnt=-5 — moved to error log." },
      { level: "WARNING", message: "[day.csv | Row 668] Extreme weather anomaly (Hurricane Sandy, cnt=22) — retained with flag." },
    ],
  },
};

let currentLogs = [];
let usingLiveApi = false;

// --- Helpers ---
function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function formatNumber(val, decimals = 0) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return "--";
  return Number(val).toLocaleString("en-US", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

function setStatusBadge(isLive) {
  usingLiveApi = isLive;
  const badge = document.getElementById("api-status");
  badge.className = `status-pill ${isLive ? "status-live" : "status-demo"}`;
  badge.textContent = isLive ? "Flask API Connected" : "Demo Mode (Mock Data)";
}

async function fetchJson(endpoint, fallback) {
  try {
    const res = await fetch(`${API_BASE}${endpoint}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    setStatusBadge(true);
    return data;
  } catch {
    setStatusBadge(false);
    return fallback;
  }
}

// --- Renderers ---
function renderOverview(data) {
  document.getElementById("kpi-total").textContent = formatNumber(data.total_rentals);
  document.getElementById("kpi-daily-avg").textContent = formatNumber(data.daily_avg, 1);
  document.getElementById("kpi-peak-hour").textContent = data.peak_hour ?? "--";
  document.getElementById("kpi-registered-pct").textContent =
    data.registered_pct != null ? `${Number(data.registered_pct).toFixed(1)}%` : "--";

  const tbody = document.getElementById("stats-table-body");
  tbody.innerHTML = (data.stats || [])
    .map(
      (row) => `
      <tr>
        <td><strong>${escapeHtml(row.metric)}</strong></td>
        <td>${formatNumber(row.mean, 2)}</td>
        <td>${formatNumber(row.std, 2)}</td>
        <td>${formatNumber(row.min, 2)}</td>
        <td>${formatNumber(row.max, 2)}</td>
      </tr>`
    )
    .join("");
}

function renderCharts(charts) {
  const grid = document.getElementById("charts-grid");
  grid.innerHTML = "";

  charts.forEach((chart) => {
    const card = document.createElement("article");
    card.className = "card chart-card";

    const imgWrap = document.createElement("div");
    imgWrap.className = "chart-img-wrap";

    const img = document.createElement("img");
    img.src = `${API_BASE}${chart.url}`;
    img.alt = chart.title;

    img.onerror = () => {
      imgWrap.innerHTML = `
        <div class="chart-placeholder">
          <strong>Chart image not found</strong><br />
          Run <code>visualizer.py</code> to generate <code>${escapeHtml(chart.url)}</code>
        </div>`;
      imgWrap.style.cursor = "default";
    };

    img.addEventListener("click", () => openModal(img.src, `${chart.title} — ${chart.description}`));
    imgWrap.appendChild(img);

    card.innerHTML = `
      <div>
        <h3>${escapeHtml(chart.title)}</h3>
        <p>${escapeHtml(chart.description)}</p>
      </div>
    `;
    card.appendChild(imgWrap);
    grid.appendChild(card);
  });
}

function renderCrosscheck(rows) {
  const passed = rows.filter((r) => r.match).length;
  const summaryEl = document.getElementById("crosscheck-summary");
  summaryEl.innerHTML = `
    <span class="badge ${passed === rows.length ? "badge-pass" : "badge-fail"}">
      ${passed} / ${rows.length} Days Matched
    </span>
  `;

  const tbody = document.getElementById("crosscheck-tbody");
  tbody.innerHTML = rows
    .map(
      (row) => `
      <tr>
        <td>${escapeHtml(row.date)}</td>
        <td>${formatNumber(row.hour_sum)}</td>
        <td>${formatNumber(row.day_total)}</td>
        <td>${formatNumber(row.diff)}</td>
        <td>
          <span class="badge ${row.match ? "badge-pass" : "badge-fail"}">
            ${row.match ? "MATCH" : "MISMATCH"}
          </span>
        </td>
      </tr>`
    )
    .join("");
}

function renderValidation(data) {
  document.getElementById("val-total").textContent = formatNumber(data.total_rows);
  document.getElementById("val-valid").textContent = formatNumber(data.valid_rows);
  document.getElementById("val-errors").textContent = formatNumber(data.error_rows);

  currentLogs = data.logs || [];
  renderLogList(currentLogs);
}

function renderLogList(logs) {
  const container = document.getElementById("log-list");
  if (!logs.length) {
    container.innerHTML = `<div class="log-empty">No matching validation log entries found.</div>`;
    return;
  }

  container.innerHTML = logs
    .map((entry) => {
      const text = typeof entry === "string" ? entry : `[${entry.level}] ${entry.message}`;
      const isError = typeof entry !== "string" && entry.level === "ERROR";
      return `<div class="log-line ${isError ? "error" : ""}">${escapeHtml(text)}</div>`;
    })
    .join("");
}

// --- Modal Controls ---
function openModal(src, caption) {
  const modal = document.getElementById("chart-modal");
  document.getElementById("modal-img").src = src;
  document.getElementById("modal-caption").textContent = caption;
  modal.classList.add("open");
  modal.setAttribute("aria-hidden", "false");
}

function closeModal() {
  const modal = document.getElementById("chart-modal");
  modal.classList.remove("open");
  modal.setAttribute("aria-hidden", "true");
}

// --- Data Loading ---
async function loadSummary() {
  const year = document.getElementById("year-filter").value;
  const season = document.getElementById("season-filter").value;
  const params = new URLSearchParams({ year, season });

  // Scale mock KPIs slightly when filtering in Demo Mode so filters feel responsive
  const scale = (year === "all" ? 1 : 0.5) * (season === "all" ? 1 : 0.25);
  const scaledFallback = {
    ...MOCK_DATA.summary,
    total_rentals: Math.round(MOCK_DATA.summary.total_rentals * scale),
  };

  const data = await fetchJson(`/api/summary?${params.toString()}`, scaledFallback);
  renderOverview(data);
}

async function loadAllData() {
  await loadSummary();

  const [charts, crosscheck, validation] = await Promise.all([
    fetchJson("/api/charts", MOCK_DATA.charts),
    fetchJson("/api/crosscheck", MOCK_DATA.crosscheck),
    fetchJson("/api/validation-logs", MOCK_DATA.validation),
  ]);

  renderCharts(charts);
  renderCrosscheck(crosscheck);
  renderValidation(validation);
}

// --- Event Listeners ---
document.addEventListener("DOMContentLoaded", () => {
  // Navigation tabs
  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.dataset.section;
      document.querySelectorAll(".nav-btn").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".section").forEach((s) => s.classList.remove("active"));

      btn.classList.add("active");
      document.getElementById(`section-${target}`).classList.add("active");
      document.getElementById("page-title").textContent = SECTION_TITLES[target];
    });
  });

  // Filters & refresh
  document.getElementById("year-filter").addEventListener("change", loadSummary);
  document.getElementById("season-filter").addEventListener("change", loadSummary);
  document.getElementById("refresh-btn").addEventListener("click", loadAllData);

  // Log search filter
  document.getElementById("log-search").addEventListener("input", (e) => {
    const q = e.target.value.trim().toLowerCase();
    const filtered = currentLogs.filter((entry) => {
      const text = typeof entry === "string" ? entry : `${entry.level} ${entry.message}`;
      return text.toLowerCase().includes(q);
    });
    renderLogList(filtered);
  });

  // Modal closing
  document.getElementById("modal-close").addEventListener("click", closeModal);
  document.getElementById("chart-modal").addEventListener("click", (e) => {
    if (e.target.id === "chart-modal") closeModal();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeModal();
  });

  loadAllData();
});