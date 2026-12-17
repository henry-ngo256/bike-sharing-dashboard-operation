(() => {
  "use strict";

  const DEFAULT_TEMP_SCALE_CELSIUS = 41.0;

  const TAB_TITLES = {
    overview: "Overview",
    hourly: "Hourly Trends",
    weather: "Weather & Season",
    anomalies: "Anomalies",
    crosscheck: "Cross-Check",
  };

  const MONTH_LABELS = {
    1: "January",
    2: "February",
    3: "March",
    4: "April",
    5: "May",
    6: "June",
    7: "July",
    8: "August",
    9: "September",
    10: "October",
    11: "November",
    12: "December",
  };

  const SEASON_MONTHS = {
    1: [1, 2, 3],
    2: [4, 5, 6],
    3: [7, 8, 9],
    4: [10, 11, 12],
  };

  const elements = {
    appShell: document.getElementById("app-shell"),
    sidebarToggleBtn: document.getElementById("sidebar-toggle-btn"),
    breadcrumbCurrent: document.getElementById("breadcrumb-current"),
    pageHeading: document.getElementById("page-heading"),
    headerDatasetPill: document.getElementById("header-dataset-pill"),
    feedbackBanner: document.getElementById("feedback-banner"),
    filterForm: document.getElementById("filter-form"),
    runAnalysisBtn: document.getElementById("run-analysis-btn"),
    resetFiltersBtn: document.getElementById("reset-filters-btn"),
    uploadControl: document.getElementById("upload-csv-control"),
    csvFileInput: document.getElementById("csv-file-input"),
    uploadBtnLabel: document.getElementById("upload-btn-label"),
    seasonSelect: document.getElementById("season-select"),
    monthSelect: document.getElementById("month-select"),
    workingdaySelect: document.getElementById("workingday-select"),
    weatherSelect: document.getElementById("weather-select"),
    hourStartInput: document.getElementById("hour-start-input"),
    hourEndInput: document.getElementById("hour-end-input"),
    peakPctInput: document.getElementById("peak-pct-input"),
    lowPctInput: document.getElementById("low-pct-input"),
    kpiSection: document.getElementById("kpi-section"),
    kpiRecords: document.getElementById("kpi-records"),
    kpiTotalSub: document.getElementById("kpi-total-sub"),
    kpiMean: document.getElementById("kpi-mean"),
    kpiMedianSub: document.getElementById("kpi-median-sub"),
    kpiTotalRentals: document.getElementById("kpi-total-rentals"),
    kpiTotalRentalsSub: document.getElementById("kpi-total-rentals-sub"),
    kpiRegPct: document.getElementById("kpi-reg-pct"),
    kpiRegSub: document.getElementById("kpi-reg-sub"),
    kpiPeakCutoff: document.getElementById("kpi-peak-cutoff"),
    kpiLowSub: document.getElementById("kpi-low-sub"),
    kpiAnomalyPct: document.getElementById("kpi-anomaly-pct"),
    kpiAnomalySub: document.getElementById("kpi-anomaly-sub"),
    peakHoursList: document.getElementById("peak-hours-list"),
    riderDonutSvg: document.getElementById("rider-donut-svg"),
    riderDonutLegend: document.getElementById("rider-donut-legend"),
    marketTotalRides: document.getElementById("market-total-rides"),
    marketMeanBadge: document.getElementById("market-mean-badge"),
    insightsList: document.getElementById("insights-list"),
    anomalyBadge: document.getElementById("anomaly-badge"),
    anomalyMeta: document.getElementById("anomaly-meta"),
    anomaliesTbody: document.getElementById("anomalies-tbody"),
    chartsGrid: document.getElementById("charts-grid"),
    crosscheckDaysInput: document.getElementById("crosscheck-days-input"),
    refreshCrosscheckBtn: document.getElementById("refresh-crosscheck-btn"),
    crosscheckSummary: document.getElementById("crosscheck-summary"),
    crosscheckTbody: document.getElementById("crosscheck-tbody"),
    chartLightbox: document.getElementById("chart-lightbox"),
    lightboxImg: document.getElementById("lightbox-img"),
    lightboxCaption: document.getElementById("lightbox-caption"),
    lightboxCloseBtn: document.getElementById("lightbox-close-btn"),
  };

  let activeAnalysisController = null;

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

  function setFiltersPending(pending) {
    elements.runAnalysisBtn?.classList.toggle("is-pending", Boolean(pending));
  }

  function setAnalysisLoading(loading) {
    if (elements.runAnalysisBtn) {
      elements.runAnalysisBtn.disabled = loading;
      elements.runAnalysisBtn.textContent = loading ? "Analyzing..." : "Run Analysis";
    }
    elements.kpiSection?.classList.toggle("is-loading", loading);
    elements.chartsGrid?.classList.toggle("is-loading", loading);
  }

  function setCrosscheckLoading(loading) {
    if (elements.refreshCrosscheckBtn) {
      elements.refreshCrosscheckBtn.disabled = loading;
      elements.refreshCrosscheckBtn.textContent = loading ? "Refreshing..." : "Refresh";
    }
    elements.crosscheckTbody?.classList.toggle("is-loading", loading);
  }

  function formatInt(value) {
    const num = Number(value);
    return Number.isFinite(num) ? Math.round(num).toLocaleString("en-US") : "0";
  }

  function formatCompact(value) {
    const num = Number(value);
    if (!Number.isFinite(num)) return "0";
    if (num >= 1_000_000) return `${(num / 1_000_000).toFixed(2)}M`;
    if (num >= 10_000) return `${(num / 1_000).toFixed(1)}K`;
    return Math.round(num).toLocaleString("en-US");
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

  function setActiveTab(tabName) {
    document.body.dataset.activeTab = tabName;
    const label = TAB_TITLES[tabName] || "Overview";
    if (elements.breadcrumbCurrent) elements.breadcrumbCurrent.textContent = label;
    if (elements.pageHeading) elements.pageHeading.textContent = label;

    const tabButtons = document.querySelectorAll("[data-tab-btn]");
    for (const btn of tabButtons) {
      if (!(btn instanceof HTMLElement)) continue;
      const isActive = btn.dataset.tabBtn === tabName;
      btn.classList.toggle("is-active", isActive);
      if (btn.hasAttribute("aria-selected")) {
        btn.setAttribute("aria-selected", isActive ? "true" : "false");
      }
    }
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
    allOpt.textContent = seasonNum !== null ? "All in Season" : "All Months";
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

  function validatePayload(payload) {
    if (
      payload.hour_start !== null &&
      payload.hour_end !== null &&
      payload.hour_start > payload.hour_end
    ) {
      return "Start Hour cannot be greater than End Hour.";
    }
    if (payload.low_percentile >= payload.peak_percentile) {
      return "Low Percentile must be less than Peak Percentile.";
    }
    return null;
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

  function renderPeakHoursList(topHours) {
    const container = elements.peakHoursList;
    if (!container) return;
    container.innerHTML = "";

    if (!Array.isArray(topHours) || topHours.length === 0) {
      const empty = document.createElement("p");
      empty.className = "empty-muted";
      empty.textContent = "No peak hour data available.";
      container.appendChild(empty);
      return;
    }

    const maxMean = Math.max(...topHours.map((item) => Number(item.mean_cnt) || 0), 1);

    for (const item of topHours) {
      const meanVal = Number(item.mean_cnt) || 0;
      const widthPct = Math.max(18, Math.min(100, (meanVal / maxMean) * 100));

      const row = document.createElement("div");
      row.className = "peak-bar-row";

      const labelEl = document.createElement("span");
      labelEl.className = "peak-hour-label";
      labelEl.textContent = item.label || `${String(item.hour ?? 0).padStart(2, "0")}:00`;

      const trackEl = document.createElement("div");
      trackEl.className = "peak-bar-track";

      const fillEl = document.createElement("div");
      fillEl.className = "peak-bar-fill";
      fillEl.style.width = `${widthPct.toFixed(1)}%`;

      const seg1 = document.createElement("span");
      seg1.className = "seg seg-1";
      const seg2 = document.createElement("span");
      seg2.className = "seg seg-2";
      const seg3 = document.createElement("span");
      seg3.className = "seg seg-3";
      fillEl.append(seg1, seg2, seg3);
      trackEl.appendChild(fillEl);

      const valEl = document.createElement("span");
      valEl.className = "peak-hour-val";
      valEl.textContent = `${formatInt(meanVal)} /hr`;

      row.append(labelEl, trackEl, valEl);
      container.appendChild(row);
    }
  }

  function buildDonutSegments(userSplit, workingdayComparison) {
    const rows = Array.isArray(workingdayComparison) ? workingdayComparison : [];
    const workday = rows.find((r) => Number(r.workingday) === 1);
    const weekend = rows.find((r) => Number(r.workingday) === 0);

    if (workday && weekend) {
      const wdReg = (Number(workday.count) || 0) * (Number(workday.mean_registered) || 0);
      const wdCas = (Number(workday.count) || 0) * (Number(workday.mean_casual) || 0);
      const weReg = (Number(weekend.count) || 0) * (Number(weekend.mean_registered) || 0);
      const weCas = (Number(weekend.count) || 0) * (Number(weekend.mean_casual) || 0);
      const total = wdReg + wdCas + weReg + weCas;

      if (total > 0) {
        return [
          { label: "Registered · Workday", value: wdReg, pct: (wdReg / total) * 100, color: "#1C1C1C" },
          { label: "Registered · Weekend", value: weReg, pct: (weReg / total) * 100, color: "#33D1FF" },
          { label: "Casual · Workday", value: wdCas, pct: (wdCas / total) * 100, color: "#71DD8C" },
          { label: "Casual · Weekend", value: weCas, pct: (weCas / total) * 100, color: "#A0BCE8" },
        ];
      }
    }

    const regPct = Math.max(0, Number(userSplit.registered_pct) || 0);
    const casPct = Math.max(0, Number(userSplit.casual_pct) || 0);
    if (regPct + casPct <= 0) {
      return [];
    }
    return [
      { label: "Registered Riders", value: Number(userSplit.registered_total) || 0, pct: regPct, color: "#1C1C1C" },
      { label: "Casual Riders", value: Number(userSplit.casual_total) || 0, pct: casPct, color: "#33D1FF" },
    ];
  }

  function renderRiderDonut(userSplit, workingdayComparison) {
    const svg = elements.riderDonutSvg;
    const legend = elements.riderDonutLegend;
    if (!svg || !legend) return;

    svg.innerHTML = "";
    legend.innerHTML = "";

    const segments = buildDonutSegments(userSplit, workingdayComparison).filter((s) => s.pct > 0);
    const svgNS = "http://www.w3.org/2000/svg";
    const radius = 50;
    const circumference = 2 * Math.PI * radius;

    if (segments.length === 0) {
      const track = document.createElementNS(svgNS, "circle");
      track.setAttribute("cx", "70");
      track.setAttribute("cy", "70");
      track.setAttribute("r", String(radius));
      track.setAttribute("fill", "none");
      track.setAttribute("stroke", "rgba(0,0,0,0.08)");
      track.setAttribute("stroke-width", "18");
      svg.appendChild(track);

      const li = document.createElement("li");
      li.className = "empty-muted";
      li.textContent = "No rider split data.";
      legend.appendChild(li);
      return;
    }

    const gap = segments.length > 1 ? 3.5 : 0;
    let offsetDeg = -90;

    for (const seg of segments) {
      const sweepDeg = (seg.pct / 100) * 360;
      const arcLen = Math.max(0, (seg.pct / 100) * circumference - gap);

      const circle = document.createElementNS(svgNS, "circle");
      circle.setAttribute("cx", "70");
      circle.setAttribute("cy", "70");
      circle.setAttribute("r", String(radius));
      circle.setAttribute("fill", "none");
      circle.setAttribute("stroke", seg.color);
      circle.setAttribute("stroke-width", "18");
      circle.setAttribute("stroke-linecap", "round");
      circle.setAttribute("stroke-dasharray", `${arcLen.toFixed(2)} ${circumference.toFixed(2)}`);
      circle.setAttribute("transform", `rotate(${offsetDeg.toFixed(2)} 70 70)`);
      svg.appendChild(circle);

      offsetDeg += sweepDeg;

      const li = document.createElement("li");
      li.className = "donut-legend-row";

      const left = document.createElement("span");
      left.className = "donut-legend-left";
      const dot = document.createElement("span");
      dot.className = "dot";
      dot.style.background = seg.color;
      const name = document.createElement("span");
      name.textContent = seg.label;
      left.append(dot, name);

      const val = document.createElement("span");
      val.className = "donut-legend-val";
      val.textContent = `${formatFloat(seg.pct, 1)}%`;

      li.append(left, val);
      legend.appendChild(li);
    }
  }

  function insightTagForText(text, idx) {
    const lower = text.toLowerCase();
    if (lower.includes("anomaly")) return { label: "Alert", cls: "tag-danger" };
    if (lower.includes("peak")) return { label: "Peak", cls: "tag-orange" };
    if (
      lower.includes("season") ||
      lower.includes("spring") ||
      lower.includes("summer") ||
      lower.includes("fall") ||
      lower.includes("winter")
    ) {
      return { label: "Season", cls: "tag-green" };
    }
    return idx % 2 === 0
      ? { label: "Riders", cls: "tag-lavender" }
      : { label: "Summary", cls: "tag-blue" };
  }

  function renderAnalysis(data) {
    const overall = data.overall || {};
    const userSplit = data.user_split || {};
    const anomalies = data.anomalies || {};
    const insights = Array.isArray(data.insights) ? data.insights : [];
    const samples = Array.isArray(anomalies.samples) ? anomalies.samples : [];
    const topHours = Array.isArray(data.top_hours) ? data.top_hours : [];
    const workingdayComparison = Array.isArray(data.workingday_comparison)
      ? data.workingday_comparison
      : [];

    if (elements.headerDatasetPill && data.source) {
      elements.headerDatasetPill.textContent = String(data.source);
    }

    if (elements.kpiRecords) elements.kpiRecords.textContent = formatInt(data.record_count);
    if (elements.kpiTotalSub) elements.kpiTotalSub.textContent = `of ${formatInt(data.total_records)} total`;
    if (elements.kpiMean) elements.kpiMean.textContent = formatFloat(overall.mean, 2);
    if (elements.kpiMedianSub) elements.kpiMedianSub.textContent = `Median: ${formatFloat(overall.median, 2)}`;
    if (elements.kpiTotalRentals) elements.kpiTotalRentals.textContent = formatCompact(overall.sum);
    if (elements.kpiTotalRentalsSub) elements.kpiTotalRentalsSub.textContent = `${formatInt(overall.sum)} rides`;
    if (elements.kpiRegPct) elements.kpiRegPct.textContent = `${formatFloat(userSplit.registered_pct, 2)}%`;
    if (elements.kpiRegSub) elements.kpiRegSub.textContent = `Casual: ${formatFloat(userSplit.casual_pct, 2)}%`;
    if (elements.kpiPeakCutoff) elements.kpiPeakCutoff.textContent = formatFloat(data.peak_cutoff, 2);
    if (elements.kpiLowSub) elements.kpiLowSub.textContent = `Low: ${formatFloat(data.low_cutoff, 2)} / hr`;
    if (elements.kpiAnomalyPct) elements.kpiAnomalyPct.textContent = `${formatFloat(anomalies.pct, 2)}%`;
    if (elements.kpiAnomalySub) elements.kpiAnomalySub.textContent = `${formatInt(anomalies.count)} hours`;

    if (elements.marketTotalRides) elements.marketTotalRides.textContent = `${formatInt(overall.sum)} rides`;
    if (elements.marketMeanBadge) elements.marketMeanBadge.textContent = `${formatFloat(overall.mean, 2)} / hr avg`;

    renderPeakHoursList(topHours);
    renderRiderDonut(userSplit, workingdayComparison);

    if (elements.insightsList) {
      elements.insightsList.innerHTML = "";
      if (insights.length === 0) {
        const li = document.createElement("li");
        li.textContent = data.message || "No insights available.";
        elements.insightsList.appendChild(li);
      } else {
        insights.forEach((rawText, idx) => {
          const text = String(rawText);
          const tag = insightTagForText(text, idx);
          const li = document.createElement("li");

          const body = document.createElement("span");
          body.className = "insight-body";
          body.textContent = text;

          const pill = document.createElement("span");
          pill.className = `insight-tag ${tag.cls}`;
          pill.textContent = tag.label;

          li.append(body, pill);
          elements.insightsList.appendChild(li);
        });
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
            <td class="num">${formatInt(row.cnt)}</td>
            <td class="num">${formatInt(row.registered)}</td>
            <td class="num">${formatInt(row.casual)}</td>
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
        `${checked} dates checked · ${passed} passed · ${failed} failed · Temp tolerance: ±${formatFloat(tolCelsius, 2)}°C`;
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
        <td class="num">${formatInt(row.hours_present)}/24</td>
        <td class="num">${formatFloat(row.hourly_cnt_mean, 1)} / ${formatInt(row.hourly_cnt_max)}</td>
        <td class="num">${formatInt(row.hourly_cnt_sum)}</td>
        <td class="num">${formatInt(row.daily_cnt)}</td>
        <td class="num">${diffSign}</td>
        <td class="num" title="Normalized: ${formatFloat(row.hourly_temp_mean, 4)}">${formatFloat(hourlyTempC, 2)}°C</td>
        <td class="num" title="Normalized: ${formatFloat(row.daily_temp, 4)}">${formatFloat(dailyTempC, 2)}°C</td>
        <td class="num" title="Normalized diff: ${formatFloat(row.temp_diff, 4)}">${formatFloat(tempDiffC, 2)}°C</td>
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
    const payload = collectPayload();
    const validationError = validatePayload(payload);
    if (validationError) {
      showFeedback(validationError, true);
      return;
    }

    if (activeAnalysisController) {
      activeAnalysisController.abort();
    }
    const controller = new AbortController();
    activeAnalysisController = controller;

    setFiltersPending(false);
    setAnalysisLoading(true);
    try {
      const response = await fetch("/api/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
        signal: controller.signal,
      });
      const data = await response.json();
      if (!response.ok || data.status === "error") {
        throw new Error(data.message || "Failed to analyze dataset.");
      }
      renderAnalysis(data);
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") {
        return;
      }
      const msg = err instanceof Error ? err.message : String(err);
      showFeedback(msg, true);
    } finally {
      if (activeAnalysisController === controller) {
        activeAnalysisController = null;
        setAnalysisLoading(false);
      }
    }
  }

  async function loadCrosscheckRequest() {
    const rawDays = optionalNumber(elements.crosscheckDaysInput?.value);
    const days = rawDays !== null ? Math.max(1, Math.min(365, Math.round(rawDays))) : 10;
    if (elements.crosscheckDaysInput) {
      elements.crosscheckDaysInput.value = String(days);
    }

    setCrosscheckLoading(true);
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
    } finally {
      setCrosscheckLoading(false);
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
    if (elements.uploadBtnLabel) elements.uploadBtnLabel.textContent = "Uploading...";
    try {
      const response = await fetch("/api/upload", {
        method: "POST",
        body: formData,
      });
      if (response.status === 401) {
        window.location.assign("/admin?next=upload");
        return;
      }
      const data = await response.json();
      if (!response.ok || data.status === "error") {
        throw new Error(data.message || "CSV upload failed.");
      }
      showFeedback(
        `Loaded '${data.source}' (${formatInt(data.record_count)} valid rows, ${formatInt(data.validation_issues_count)} logged issues).`,
        false
      );
      await Promise.all([runAnalysisRequest(), loadCrosscheckRequest()]);
    } catch (err) {
      const msg = err instanceof Error ? err.message : String(err);
      showFeedback(msg, true);
    } finally {
      if (elements.uploadBtnLabel) elements.uploadBtnLabel.textContent = "Upload CSV";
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
    setFiltersPending(false);
    hideFeedback();
    runAnalysisRequest();
  }

  function openChartLightbox(img, captionText) {
    const dialog = elements.chartLightbox;
    if (!(dialog instanceof HTMLDialogElement) || !(elements.lightboxImg instanceof HTMLImageElement)) {
      return;
    }
    elements.lightboxImg.src = img.currentSrc || img.src;
    elements.lightboxImg.alt = img.alt;
    if (elements.lightboxCaption) {
      elements.lightboxCaption.textContent = captionText || img.alt || "Chart Preview";
    }
    dialog.showModal();
  }

  elements.sidebarToggleBtn?.addEventListener("click", () => {
    if (!elements.appShell) return;
    const collapsed = elements.appShell.classList.toggle("sidebar-collapsed");
    elements.sidebarToggleBtn?.setAttribute("aria-expanded", collapsed ? "false" : "true");
  });

  for (const btn of document.querySelectorAll("[data-tab-btn]")) {
    btn.addEventListener("click", () => {
      const targetTab = btn.getAttribute("data-tab-btn");
      if (targetTab) setActiveTab(targetTab);
    });
  }

  elements.seasonSelect?.addEventListener("change", () => {
    syncMonthOptionsWithSeason();
    setFiltersPending(true);
  });
  elements.monthSelect?.addEventListener("change", () => {
    const monthNum = optionalNumber(elements.monthSelect?.value);
    if (monthNum !== null) {
      const seasonEntry = Object.entries(SEASON_MONTHS).find(([, months]) =>
        months.includes(monthNum),
      );
      if (seasonEntry && elements.seasonSelect instanceof HTMLSelectElement) {
        elements.seasonSelect.value = seasonEntry[0];
        syncMonthOptionsWithSeason();
      }
    }
    setFiltersPending(true);
  });
  elements.workingdaySelect?.addEventListener("change", () => setFiltersPending(true));
  elements.weatherSelect?.addEventListener("change", () => setFiltersPending(true));

  for (const inputEl of [
    elements.hourStartInput,
    elements.hourEndInput,
    elements.peakPctInput,
    elements.lowPctInput,
  ]) {
    inputEl?.addEventListener("input", () => setFiltersPending(true));
    inputEl?.addEventListener("change", () => setFiltersPending(true));
  }

  elements.filterForm?.addEventListener("submit", (e) => {
    e.preventDefault();
    runAnalysisRequest();
  });
  elements.filterForm?.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      runAnalysisRequest();
    }
  });

  elements.runAnalysisBtn?.addEventListener("click", runAnalysisRequest);
  elements.resetFiltersBtn?.addEventListener("click", resetFilters);
  elements.uploadControl?.addEventListener("click", (event) => {
    if (document.body.dataset.adminAuthenticated !== "true") {
      event.preventDefault();
      window.location.assign("/admin?next=upload");
    }
  });
  elements.csvFileInput?.addEventListener("change", handleFileUpload);
  elements.refreshCrosscheckBtn?.addEventListener("click", loadCrosscheckRequest);
  elements.crosscheckDaysInput?.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      loadCrosscheckRequest();
    }
  });

  elements.chartsGrid?.addEventListener("click", (e) => {
    const target = e.target;
    if (!(target instanceof HTMLElement)) return;
    const trigger = target.closest(".chart-trigger");
    if (!trigger) return;
    const img = trigger.querySelector("img");
    const block = trigger.closest(".block");
    const caption =
      block?.querySelector(".block-title")?.textContent ??
      block?.querySelector(".block-tab.is-active")?.textContent ??
      "";
    if (img instanceof HTMLImageElement) {
      openChartLightbox(img, caption);
    }
  });

  elements.lightboxCloseBtn?.addEventListener("click", () => {
    if (elements.chartLightbox instanceof HTMLDialogElement) {
      elements.chartLightbox.close();
    }
  });

  elements.chartLightbox?.addEventListener("click", (e) => {
    if (e.target === elements.chartLightbox && elements.chartLightbox instanceof HTMLDialogElement) {
      elements.chartLightbox.close();
    }
  });

  if (new URLSearchParams(window.location.search).get("upload") === "1") {
    showFeedback("Login successfully. Click Upload CSV to choose file.", false);
  }

  document.addEventListener("DOMContentLoaded", async () => {
    syncMonthOptionsWithSeason();
    await Promise.all([runAnalysisRequest(), loadCrosscheckRequest()]);
  });
})();
