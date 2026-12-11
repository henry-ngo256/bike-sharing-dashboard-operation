(() => {
  "use strict";

  const DEFAULT_TEMP_SCALE_CELSIUS = 41.0;

  const MONTH_LABELS = {
    1: "01 - Jan",
    2: "02 - Feb",
    3: "03 - Mar",
    4: "04 - Apr",
    5: "05 - May",
    6: "06 - Jun",
    7: "07 - Jul",
    8: "08 - Aug",
    9: "09 - Sep",
    10: "10 - Oct",
    11: "11 - Nov",
    12: "12 - Dec",
  };

  const SEASON_MONTHS = {
    1: [1, 2, 3],
    2: [4, 5, 6],
    3: [7, 8, 9],
    4: [10, 11, 12],
  };

  const elements = {
    datasetBadge: document.getElementById("dataset-badge"),
    feedbackBanner: document.getElementById("feedback-banner"),
    filterForm: document.getElementById("filter-form"),
    runAnalysisBtn: document.getElementById("run-analysis-btn"),
    resetFiltersBtn: document.getElementById("reset-filters-btn"),
    csvFileInput: document.getElementById("csv-file-input"),
    seasonSelect: document.getElementById("season-select"),
    monthSelect: document.getElementById("month-select"),
    workingdaySelect: document.getElementById("workingday-select"),
    weatherSelect: document.getElementById("weather-select"),
    hourStartInput: document.getElementById("hour-start-input"),
    hourEndInput: document.getElementById("hour-end-input"),
    peakPctInput: document.getElementById("peak-pct-input"),
    lowPctInput: document.getElementById("low-pct-input"),
    kpiRecords: document.getElementById("kpi-records"),
    kpiTotalSub: document.getElementById("kpi-total-sub"),
    kpiMean: document.getElementById("kpi-mean"),
    kpiMedianSub: document.getElementById("kpi-median-sub"),
    kpiRegPct: document.getElementById("kpi-reg-pct"),
    kpiRegSub: document.getElementById("kpi-reg-sub"),
    kpiPeakCutoff: document.getElementById("kpi-peak-cutoff"),
    kpiLowSub: document.getElementById("kpi-low-sub"),
    insightsList: document.getElementById("insights-list"),
    anomalyBadge: document.getElementById("anomaly-badge"),
    anomalyMeta: document.getElementById("anomaly-meta"),
    anomaliesTbody: document.getElementById("anomalies-tbody"),
    crosscheckDaysInput: document.getElementById("crosscheck-days-input"),
    refreshCrosscheckBtn: document.getElementById("refresh-crosscheck-btn"),
    crosscheckSummary: document.getElementById("crosscheck-summary"),
    crosscheckTbody: document.getElementById("crosscheck-tbody"),
  };

  function showFeedback(message, isError = false) {
    if (!elements.feedbackBanner) return;
    elements.feedbackBanner.textContent = message;
    elements.feedbackBanner.classList.remove("hidden", "info", "error");
    elements.feedbackBanner.classList.add(isError ? "error" : "info");
  }

  function hideFeedback() {
    if (!elements.feedbackBanner) return;
    elements.feedbackBanner.classList.add("hidden");
  }

  function formatInt(value) {
    const num = Number(value);
    return Number.isFinite(num) ? Math.round(num).toLocaleString("en-US") : "0";
  }

  function formatFloat(value, digits = 2) {
    const num = Number(value);
    return Number.isFinite(num) ? num.toFixed(digits) : (0).toFixed(digits);
  }

  function optionalNumber(raw) {
    if (raw === null || raw === undefined) return null;
    const trimmed = String(raw).trim();
    if (trimmed === "") return null;
    const parsed = Number(trimmed);
    return Number.isFinite(parsed) ? parsed : null;
  }

  function syncMonthOptionsWithSeason() {
    const seasonEl = elements.seasonSelect;
    const monthEl = elements.monthSelect;
    if (!(seasonEl instanceof HTMLSelectElement) || !(monthEl instanceof HTMLSelectElement)) {
      return;
    }

    const seasonNum = optionalNumber(seasonEl.value);
    const prevMonth = optionalNumber(monthEl.value);
    const allowedMonths =
      seasonNum !== null && Object.prototype.hasOwnProperty.call(SEASON_MONTHS, seasonNum)
        ? SEASON_MONTHS[seasonNum]
        : [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12];

    monthEl.innerHTML = "";

    const allOpt = document.createElement("option");
    allOpt.value = "";
    allOpt.textContent = seasonNum !== null ? "All Months in Season" : "All Months";
    monthEl.appendChild(allOpt);

    for (const m of allowedMonths) {
      const opt = document.createElement("option");
      opt.value = String(m);
      opt.textContent = MONTH_LABELS[m];
      monthEl.appendChild(opt);
    }

    if (prevMonth !== null && allowedMonths.includes(prevMonth)) {
      monthEl.value = String(prevMonth);
    } else {
      monthEl.value = "";
    }
  }

  function collectPayload() {
    return {
      season: optionalNumber(elements.seasonSelect?.value),
      month: optionalNumber(elements.monthSelect?.value),
      workingday: optionalNumber(elements.workingdaySelect?.value),
      weathersit: optionalNumber(elements.weatherSelect?.value),
      hour_start: optionalNumber(elements.hourStartInput?.value),
      hour_end: optionalNumber(elements.hourEndInput?.value),
      peak_percentile: optionalNumber(elements.peakPctInput?.value) ?? 80.0,
      low_percentile: optionalNumber(elements.lowPctInput?.value) ?? 20.0,
    };
  }

  function updateCharts(chartsMap) {
    const chartKeys = [
      "hourly_profile",
      "season_demand",
      "weather_impact",
      "workingday_split",
      "top_hours",
    ];
    const cacheBuster = `t=${Date.now()}`;
    for (const key of chartKeys) {
      const img = document.getElementById(`chart-${key}`);
      if (!(img instanceof HTMLImageElement)) continue;
      const baseUrl =
        chartsMap && typeof chartsMap[key] === "string"
          ? chartsMap[key]
          : `/api/charts/${key}.png`;
      const sep = baseUrl.includes("?") ? "&" : "?";
      img.src = `${baseUrl}${sep}${cacheBuster}`;
    }
  }

  function renderAnalysis(data) {
    const overall = data.overall || {};
    const userSplit = data.user_split || {};
    const anomalies = data.anomalies || {};
    const insights = Array.isArray(data.insights) ? data.insights : [];
    const samples = Array.isArray(anomalies.samples) ? anomalies.samples : [];

    if (elements.datasetBadge) {
      const source = data.source || "hour.csv";
      const issuesCount = Number(data.validation_issues_count || 0);
      elements.datasetBadge.textContent = `${source} · ${formatInt(data.record_count)} rows · ${issuesCount} log issues`;
      elements.datasetBadge.className = "badge badge-success";
    }

    if (elements.kpiRecords) elements.kpiRecords.textContent = formatInt(data.record_count);
    if (elements.kpiTotalSub) elements.kpiTotalSub.textContent = `of ${formatInt(data.total_records)} total`;
    if (elements.kpiMean) elements.kpiMean.textContent = formatFloat(overall.mean, 2);
    if (elements.kpiMedianSub) elements.kpiMedianSub.textContent = `Median: ${formatFloat(overall.median, 2)}`;
    if (elements.kpiRegPct) elements.kpiRegPct.textContent = `${formatFloat(userSplit.registered_pct, 2)}%`;
    if (elements.kpiRegSub) elements.kpiRegSub.textContent = `Casual: ${formatFloat(userSplit.casual_pct, 2)}%`;
    if (elements.kpiPeakCutoff) elements.kpiPeakCutoff.textContent = formatFloat(data.peak_cutoff, 2);
    if (elements.kpiLowSub) elements.kpiLowSub.textContent = `Low: ${formatFloat(data.low_cutoff, 2)} / hr`;

    if (elements.insightsList) {
      elements.insightsList.innerHTML = "";
      if (insights.length === 0) {
        const li = document.createElement("li");
        li.textContent = data.message || "No insights available.";
        elements.insightsList.appendChild(li);
      } else {
        for (const text of insights) {
          const li = document.createElement("li");
          li.textContent = String(text);
          elements.insightsList.appendChild(li);
        }
      }
    }

    if (elements.anomalyBadge) {
      elements.anomalyBadge.textContent = `${formatInt(anomalies.count)} hours (${formatFloat(anomalies.pct, 2)}%)`;
    }
    if (elements.anomalyMeta) {
      elements.anomalyMeta.textContent = `Threshold: ${formatFloat(anomalies.threshold, 2)} rentals/hour`;
    }

    if (elements.anomaliesTbody) {
      elements.anomaliesTbody.innerHTML = "";
      if (samples.length === 0) {
        elements.anomaliesTbody.innerHTML =
          `<tr><td colspan="5" class="empty-cell">No anomaly hours above threshold.</td></tr>`;
      } else {
        for (const row of samples) {
          const tr = document.createElement("tr");
          tr.innerHTML = `
            <td>${row.dteday ?? ""}</td>
            <td>${String(row.hr ?? 0).padStart(2, "0")}:00</td>
            <td>${formatInt(row.cnt)}</td>
            <td>${formatInt(row.registered)}</td>
            <td>${formatInt(row.casual)}</td>
          `;
          elements.anomaliesTbody.appendChild(tr);
        }
      }
    }

    updateCharts(data.charts);
  }

function toCelsius(normalizedValue, scale = DEFAULT_TEMP_SCALE_CELSIUS) {
    const num = Number(normalizedValue);
    return Number.isFinite(num) ? num * scale : 0;
  }

  function renderCrosscheck(report) {
    const rows = Array.isArray(report.results) ? report.results : [];
    const tempScale = Number(report.temp_scale_celsius) || DEFAULT_TEMP_SCALE_CELSIUS;
    const rawTol = Number(report.temp_tolerance ?? 0.05);
    const tolCelsius = toCelsius(rawTol, tempScale);

    if (elements.crosscheckSummary) {
      const checked = Number(report.days_checked || 0);
      const passed = Number(report.passed_days || 0);
      const failed = Number(report.failed_days || 0);
      elements.crosscheckSummary.textContent =
        `Checked ${checked} dates · Passed: ${passed} · Failed: ${failed} · ` +
        `Temp tolerance: ${formatFloat(tolCelsius, 2)}°C (backend normalized: ${formatFloat(rawTol, 2)})`;
    }

    if (!elements.crosscheckTbody) return;
    elements.crosscheckTbody.innerHTML = "";

    if (rows.length === 0) {
      elements.crosscheckTbody.innerHTML =
        `<tr><td colspan="11" class="empty-cell">${report.message || "No cross-check rows available."}</td></tr>`;
      return;
    }

    for (const row of rows) {
      const passed = Boolean(row.passed);
      const diffVal = Number(row.cnt_diff || 0);
      const diffSign = diffVal > 0 ? `+${formatInt(diffVal)}` : formatInt(diffVal);

      const hourlyTempC = toCelsius(row.hourly_temp_mean, tempScale);
      const dailyTempC = toCelsius(row.daily_temp, tempScale);
      const tempDiffC = toCelsius(row.temp_diff, tempScale);

      const casualMatch = Number(row.hourly_casual_sum) === Number(row.daily_casual);
      const regMatch = Number(row.hourly_registered_sum) === Number(row.daily_registered);
      const splitMatched = casualMatch && regMatch;
      const splitTooltip =
        `Casual: ${formatInt(row.hourly_casual_sum)} vs ${formatInt(row.daily_casual)} | ` +
        `Registered: ${formatInt(row.hourly_registered_sum)} vs ${formatInt(row.daily_registered)}`;

      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td>${row.dteday ?? ""}</td>
        <td>${formatInt(row.hours_present)}/24</td>
        <td>${formatFloat(row.hourly_cnt_mean, 1)} / ${formatInt(row.hourly_cnt_max)}</td>
        <td>${formatInt(row.hourly_cnt_sum)}</td>
        <td>${formatInt(row.daily_cnt)}</td>
        <td>${diffSign}</td>
        <td title="Backend normalized: ${formatFloat(row.hourly_temp_mean, 4)}">${formatFloat(hourlyTempC, 2)}°C</td>
        <td title="Backend normalized: ${formatFloat(row.daily_temp, 4)}">${formatFloat(dailyTempC, 2)}°C</td>
        <td title="Backend normalized diff: ${formatFloat(row.temp_diff, 4)}">${formatFloat(tempDiffC, 2)}°C</td>
        <td title="${splitTooltip}">
          <span class="badge ${splitMatched ? "badge-success" : "badge-danger"}">
            ${splitMatched ? "Exact Match" : "Mismatch"}
          </span>
        </td>
        <td>
          <span class="badge ${passed ? "badge-success" : "badge-danger"}">
            ${passed ? "PASS" : "FAIL"}
          </span>
        </td>
      `;
      elements.crosscheckTbody.appendChild(tr);
    }
  }

  async function runAnalysisRequest() {
    hideFeedback();
    if (elements.runAnalysisBtn) elements.runAnalysisBtn.disabled = true;
    try {
      const response = await fetch("/api/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(collectPayload()),
      });
      const data = await response.json();
      if (!response.ok || data.status === "error") {
        throw new Error(data.message || "Failed to analyze dataset.");
      }
      renderAnalysis(data);
    } catch (err) {
      const msg = err instanceof Error ? err.message : String(err);
      showFeedback(msg, true);
    } finally {
      if (elements.runAnalysisBtn) elements.runAnalysisBtn.disabled = false;
    }
  }

  async function loadCrosscheckRequest() {
    const rawDays = optionalNumber(elements.crosscheckDaysInput?.value);
    const days = rawDays !== null ? Math.max(1, Math.min(365, Math.round(rawDays))) : 10;
    if (elements.crosscheckDaysInput) {
      elements.crosscheckDaysInput.value = String(days);
    }

    try {
      const response = await fetch(`/api/crosscheck?days=${days}`);
      const report = await response.json();
      if (!response.ok || report.status === "error") {
        throw new Error(report.message || "Failed to load cross-check data.");
      }
      renderCrosscheck(report);
    } catch (err) {
      const msg = err instanceof Error ? err.message : String(err);
      showFeedback(msg, true);
    }
  }

  async function handleFileUpload(event) {
    const input = event.target;
    if (!(input instanceof HTMLInputElement) || !input.files || input.files.length === 0) {
      return;
    }
    const file = input.files[0];
    const formData = new FormData();
    formData.append("file", file);

    hideFeedback();
    try {
      const response = await fetch("/api/upload", {
        method: "POST",
        body: formData,
      });
      const data = await response.json();
      if (!response.ok || data.status === "error") {
        throw new Error(data.message || "CSV upload failed.");
      }
      showFeedback(
        `Loaded '${data.source}' (${formatInt(data.record_count)} valid rows, ${formatInt(data.validation_issues_count)} logged issues).`,
        false
      );
      await runAnalysisRequest();
      await loadCrosscheckRequest();
    } catch (err) {
      const msg = err instanceof Error ? err.message : String(err);
      showFeedback(msg, true);
    } finally {
      input.value = "";
    }
  }

  function resetFilters() {
    if (elements.filterForm instanceof HTMLFormElement) {
      elements.filterForm.reset();
    }
    if (elements.peakPctInput instanceof HTMLInputElement) elements.peakPctInput.value = "80";
    if (elements.lowPctInput instanceof HTMLInputElement) elements.lowPctInput.value = "20";
    syncMonthOptionsWithSeason();
    hideFeedback();
    runAnalysisRequest();
  }

  elements.seasonSelect?.addEventListener("change", syncMonthOptionsWithSeason);
  elements.filterForm?.addEventListener("submit", (e) => {
    e.preventDefault();
    runAnalysisRequest();
  });
  elements.runAnalysisBtn?.addEventListener("click", runAnalysisRequest);
  elements.resetFiltersBtn?.addEventListener("click", resetFilters);
  elements.csvFileInput?.addEventListener("change", handleFileUpload);
  elements.refreshCrosscheckBtn?.addEventListener("click", loadCrosscheckRequest);

  document.addEventListener("DOMContentLoaded", async () => {
    syncMonthOptionsWithSeason();
    await runAnalysisRequest();
    await loadCrosscheckRequest();
  });
})();