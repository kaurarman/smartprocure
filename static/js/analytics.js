/**
 * SmartProcure Analytics & ML Evaluation Charts (Plotly.js + Live What-If Simulator)
 */

(() => {
  async function loadAnalytics() {
    const res = await fetch("/api/analytics/summary");
    const data = await res.json();

    const ml = data.ml_metrics || {};
    const reg = ml.regression || {};
    const cls = ml.classification || {};

    document.getElementById("mlR2").textContent = reg.r2_score ?? "-";
    document.getElementById("mlMae").textContent = reg.mae_minutes ?? "-";
    document.getElementById("mlAcc").textContent = cls.accuracy ? `${(cls.accuracy * 100).toFixed(1)}%` : "-";
    document.getElementById("mlF1").textContent = cls.macro_f1 ?? "-";
    document.getElementById("anQuintals").textContent = data.kpis.total_quintals_procured;
    document.getElementById("anCompleted").textContent = data.kpis.completed_procurements;
    document.getElementById("anMsp").textContent = "₹" + Math.round(data.kpis.total_msp_disbursed_inr).toLocaleString("en-IN");
    document.getElementById("anQueue").textContent = data.kpis.active_queue_total;

    // 1. Centre Queue & Wait Time
    const cs = data.centre_stats || [];
    Plotly.newPlot(
      "chartCentreWorkload",
      [
        {
          x: cs.map((c) => c.code),
          y: cs.map((c) => c.queue_size),
          name: "Active Queue (Farmers)",
          type: "bar",
          marker: { color: "#246b32" },
        },
        {
          x: cs.map((c) => c.code),
          y: cs.map((c) => c.predicted_wait_minutes),
          name: "Predicted Wait (min)",
          type: "bar",
          marker: { color: "#a93b19" },
        },
      ],
      {
        barmode: "group",
        margin: { t: 20, r: 20, b: 40, l: 45 },
        legend: { orientation: "h", y: 1.12 },
      },
      { responsive: true }
    );

    // 2. Hourly Trend
    const ht = data.hourly_trend || [];
    Plotly.newPlot(
      "chartHourlyTrend",
      [
        {
          x: ht.map((h) => h.hour),
          y: ht.map((h) => h.avg_wait_minutes),
          name: "Avg Wait (min)",
          type: "scatter",
          mode: "lines+markers",
          line: { color: "#a93b19", width: 3 },
        },
        {
          x: ht.map((h) => h.hour),
          y: ht.map((h) => h.avg_queue_size),
          name: "Avg Queue Size",
          type: "scatter",
          mode: "lines+markers",
          line: { color: "#1d4ed8", width: 2, dash: "dot" },
        },
      ],
      {
        margin: { t: 20, r: 20, b: 40, l: 45 },
        legend: { orientation: "h", y: 1.12 },
      },
      { responsive: true }
    );

    // 3. Crop Volume
    const crops = Object.keys(data.crop_totals || {});
    const qtys = Object.values(data.crop_totals || {});
    Plotly.newPlot(
      "chartCropVolume",
      [
        {
          labels: crops.length ? crops : ["Wheat"],
          values: qtys.length ? qtys : [1],
          type: "pie",
          hole: 0.45,
          marker: { colors: ["#184e23", "#246b32", "#a93b19", "#d97706", "#0284c7", "#65a30d"] },
        },
      ],
      { margin: { t: 15, r: 15, b: 15, l: 15 } },
      { responsive: true }
    );

    // 4. Feature Importance
    const fi = (ml.top_feature_importances || []).slice().reverse();
    Plotly.newPlot(
      "chartFeatureImportance",
      [
        {
          y: fi.map((f) => f.feature),
          x: fi.map((f) => f.importance),
          type: "bar",
          orientation: "h",
          marker: { color: "#d97706" },
        },
      ],
      { margin: { t: 15, r: 20, b: 35, l: 155 } },
      { responsive: true }
    );
  }

  document.addEventListener("DOMContentLoaded", async () => {
    await loadAnalytics();

    document.getElementById("retrainMlBtn").addEventListener("click", async () => {
      window.SmartVoice.showToast("Retraining Random Forest models...", "info");
      await fetch("/api/ml/retrain", { method: "POST" });
      document.getElementById("evalPlotImg").src = `/static/charts/model_evaluation.png?t=${Date.now()}`;
      await loadAnalytics();
      window.SmartVoice.showToast("Models retrained & metrics updated!", "success");
    });

    document.getElementById("mlSimForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const payload = {
        queue_size: Number(document.getElementById("simQueue").value),
        active_counters: Number(document.getElementById("simCounters").value),
        centre_capacity: Number(document.getElementById("simCap").value),
        avg_processing_time_min: Number(document.getElementById("simService").value),
        crop_type: document.getElementById("simCrop").value,
        hour_of_day: Number(document.getElementById("simHour").value),
        is_peak_season: true,
      };
      const res = await fetch("/api/ml/predict", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const pred = await res.json();
      document.getElementById("simResultBox").innerHTML = `
        <div class="d-flex justify-content-between align-items-center mb-1">
          <span>Predicted Waiting Time:</span>
          <strong class="fs-5 text-primary">${pred.predicted_wait_minutes} min</strong>
        </div>
        <div class="d-flex justify-content-between align-items-center mb-1">
          <span>Delay Risk Class:</span>
          <span class="badge risk-badge-${pred.delay_risk}">${pred.delay_risk}</span>
        </div>
        <div class="text-muted">Queue/Counter: ${pred.queue_per_counter} &bull; Capacity Utilization: ${pred.utilization_pct}%</div>
      `;
    });
  });
})();
