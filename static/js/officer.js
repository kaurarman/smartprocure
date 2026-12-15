/**
 * SmartProcure Procurement Officer Dashboard Logic
 */

(() => {
  let centres = [];
  let selectedCentreId = null;
  let verifyModal = null;

  async function loadCentres() {
    const res = await fetch("/api/centres");
    centres = await res.json();
    const sel = document.getElementById("officerCentreSelect");
    const prev = sel.value;
    sel.innerHTML = centres
      .map((c) => `<option value="${c.id}">${c.code} — ${c.name} (${c.active_queue_size} waiting)</option>`)
      .join("");
    if (prev && centres.some((c) => String(c.id) === prev)) {
      sel.value = prev;
    }
    selectedCentreId = Number(sel.value || centres[0]?.id);
    renderCentreHeader();
  }

  function renderCentreHeader() {
    const c = centres.find((item) => item.id === selectedCentreId);
    if (!c) return;
    document.getElementById("offQueueSize").textContent = c.active_queue_size;
    document.getElementById("offPredWait").textContent = `~${c.predicted_wait_minutes} min`;
    const riskBadge = document.getElementById("offRiskBadge");
    riskBadge.textContent = `${c.delay_risk} Delay Risk`;
    riskBadge.className = `badge mt-1 risk-badge-${c.delay_risk}`;
    document.getElementById("activeCountersInput").value = c.active_counters;
    document.getElementById("peakSeasonSwitch").checked = Boolean(c.is_peak_season);
    document.getElementById("offCapacity").textContent = `${c.daily_capacity} qtl/day`;
  }

  async function loadQueueAndProcurements() {
    if (!selectedCentreId) return;
    const res = await fetch(`/api/tokens?centre_id=${selectedCentreId}`);
    const tokens = await res.json();

    const active = tokens
      .filter((t) => ["IN_PROCESS", "CALLED", "WAITING"].includes(t.status))
      .sort((a, b) => a.queue_position - b.queue_position);

    const completed = tokens.filter((t) => t.status === "COMPLETED");

    const qBody = document.getElementById("officerQueueBody");
    if (!active.length) {
      qBody.innerHTML = `<tr><td colspan="7" class="text-center text-muted py-4">No active tokens in queue for this centre.</td></tr>`;
    } else {
      qBody.innerHTML = active
        .map(
          (t) => `
          <tr>
            <td><strong>#${t.queue_position}</strong></td>
            <td><code>${t.token_number}</code><div class="small text-muted">${t.slot_window}</div></td>
            <td><strong>${t.farmer_name}</strong><div class="small text-muted">${t.farmer_village} &bull; ${t.farmer_phone}</div></td>
            <td>${t.crop_type} &bull; <strong>${t.quantity_quintals} qtl</strong></td>
            <td>
              <span class="fw-semibold">~${t.predicted_wait_minutes} min</span>
              <div><span class="badge risk-badge-${t.delay_risk}">${t.delay_risk}</span></div>
            </td>
            <td><span class="badge ${t.status === "IN_PROCESS" ? "text-bg-primary" : t.status === "CALLED" ? "text-bg-warning" : "text-bg-secondary"}">${t.status}</span></td>
            <td class="text-end text-nowrap">
              ${t.status === "WAITING" ? `<button class="btn btn-sm btn-outline-warning me-1 act-call" data-id="${t.id}">Call</button>` : ""}
              ${t.status !== "IN_PROCESS" ? `<button class="btn btn-sm btn-outline-primary me-1 act-process" data-id="${t.id}">Start</button>` : ""}
              <button class="btn btn-sm btn-success me-1 act-verify" data-token='${JSON.stringify({
                id: t.id,
                token_number: t.token_number,
                farmer_name: t.farmer_name,
                crop_type: t.crop_type,
                quantity_quintals: t.quantity_quintals,
              })}'>Verify &amp; Weigh</button>
              <button class="btn btn-sm btn-outline-danger act-cancel" data-id="${t.id}" title="Cancel"><i class="bi bi-x-lg"></i></button>
            </td>
          </tr>
        `
        )
        .join("");
    }

    const cBody = document.getElementById("officerCompletedBody");
    if (!completed.length) {
      cBody.innerHTML = `<tr><td colspan="8" class="text-center text-muted py-3">No completed procurements yet for this centre.</td></tr>`;
    } else {
      cBody.innerHTML = completed
        .map((t) => {
          const p = t.procurement;
          const pay = t.payment;
          return `
            <tr>
              <td><code>${t.token_number}</code></td>
              <td>${t.farmer_name}</td>
              <td>${t.crop_type}</td>
              <td>${p ? p.weighed_qty_qtl : "-"}</td>
              <td>${p ? `Grade ${p.quality_grade} (${p.moisture_pct}%)` : "-"}</td>
              <td class="fw-semibold">${p ? "₹" + p.total_amount.toLocaleString("en-IN") : "-"}</td>
              <td><span class="badge ${pay?.payment_status === "SETTLED" ? "text-bg-success" : "text-bg-warning"}">${pay?.payment_status || "PENDING"}</span></td>
              <td class="text-end">
                ${
                  pay && pay.payment_status !== "SETTLED" && pay.payment_status !== "CANCELLED"
                    ? `<button class="btn btn-sm btn-outline-success act-settle" data-pay-id="${pay.id}">Settle DBT</button>`
                    : `<span class="text-muted small">Done</span>`
                }
              </td>
            </tr>
          `;
        })
        .join("");
    }

    bindQueueActions(active);
  }

  function bindQueueActions(active) {
    document.querySelectorAll(".act-call").forEach((btn) =>
      btn.addEventListener("click", async () => {
        await fetch(`/api/tokens/${btn.dataset.id}/call`, { method: "POST" });
        window.SmartVoice.showToast("Token called to gate!", "warning");
        await refreshAll();
      })
    );

    document.querySelectorAll(".act-process").forEach((btn) =>
      btn.addEventListener("click", async () => {
        await fetch(`/api/tokens/${btn.dataset.id}/process`, { method: "POST" });
        window.SmartVoice.showToast("Token moved to weighment bay.", "info");
        await refreshAll();
      })
    );

    document.querySelectorAll(".act-cancel").forEach((btn) =>
      btn.addEventListener("click", async () => {
        await fetch(`/api/tokens/${btn.dataset.id}/cancel`, { method: "POST" });
        window.SmartVoice.showToast("Token cancelled and queue recalculated.", "secondary");
        await refreshAll();
      })
    );

    document.querySelectorAll(".act-verify").forEach((btn) =>
      btn.addEventListener("click", () => {
        const info = JSON.parse(btn.dataset.token);
        document.getElementById("verTokenId").value = info.id;
        document.getElementById("verWeighedQty").value = info.quantity_quintals;
        document.getElementById("verSummary").innerHTML =
          `<strong>${info.token_number}</strong> &bull; ${info.farmer_name} &bull; Declared: ${info.quantity_quintals} qtl of ${info.crop_type}`;
        verifyModal.show();
      })
    );

    document.querySelectorAll(".act-settle").forEach((btn) =>
      btn.addEventListener("click", async () => {
        const res = await fetch(`/api/payments/${btn.dataset.payId}/settle`, { method: "POST" });
        const data = await res.json();
        window.SmartVoice.showToast("MSP Payment settled via DBT!", "success");
        if (data.voice_alert) {
          window.SmartVoice.speak(data.voice_alert.text, data.voice_alert.language);
        }
        await refreshAll();
      })
    );

    document.getElementById("callNextBtn").onclick = async () => {
      const nextWaiting = active.find((t) => t.status === "WAITING");
      if (!nextWaiting) {
        window.SmartVoice.showToast("No WAITING tokens left in queue.", "info");
        return;
      }
      await fetch(`/api/tokens/${nextWaiting.id}/call`, { method: "POST" });
      window.SmartVoice.showToast(`Calling ${nextWaiting.token_number} (${nextWaiting.farmer_name})`, "warning");
      window.SmartVoice.speakEvent({
        event: "token_status",
        language: nextWaiting.preferred_language || window.SmartVoice.getLang(),
        token_number: nextWaiting.token_number,
        centre_name: nextWaiting.centre_name,
        queue_position: 1,
        wait_minutes: 3,
        delay_risk: "Low",
      });
      await refreshAll();
    };
  }

  async function refreshAll() {
    await loadCentres();
    await loadQueueAndProcurements();
  }

  document.addEventListener("DOMContentLoaded", async () => {
    verifyModal = new bootstrap.Modal(document.getElementById("verifyModal"));
    await refreshAll();

    document.getElementById("officerCentreSelect").addEventListener("change", async (e) => {
      selectedCentreId = Number(e.target.value);
      renderCentreHeader();
      await loadQueueAndProcurements();
    });

    document.getElementById("refreshOfficerBtn").addEventListener("click", refreshAll);

    document.getElementById("updateCountersBtn").addEventListener("click", async () => {
      const counters = Number(document.getElementById("activeCountersInput").value);
      const isPeak = document.getElementById("peakSeasonSwitch").checked;
      await fetch(`/api/centres/${selectedCentreId}/counters`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ active_counters: counters, is_peak_season: isPeak }),
      });
      window.SmartVoice.showToast("Counters updated & ML predictions refreshed!", "success");
      await refreshAll();
    });

    document.getElementById("verifyForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const tokenId = document.getElementById("verTokenId").value;
      const payload = {
        weighed_qty_qtl: Number(document.getElementById("verWeighedQty").value),
        moisture_pct: Number(document.getElementById("verMoisture").value),
        quality_grade: document.getElementById("verGrade").value,
        payment_status: document.getElementById("verPayStatus").value,
        officer_name: document.getElementById("verOfficerName").value,
      };
      const res = await fetch(`/api/tokens/${tokenId}/verify-procure`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (!res.ok) {
        window.SmartVoice.showToast(data.error || "Failed to record procurement", "danger");
        return;
      }
      verifyModal.hide();
      window.SmartVoice.showToast(`Procurement recorded for ${data.token.token_number}!`, "success");
      if (data.voice_alert) {
        window.SmartVoice.speak(data.voice_alert.text, data.voice_alert.language);
      }
      await refreshAll();
    });
  });
})();
