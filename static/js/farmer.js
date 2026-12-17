/**
 * SmartProcure Farmer Portal Logic:
 * - Farmer selection & registration
 * - ML Smart Centre Recommendation + Leaflet OpenStreetMap
 * - Virtual Token booking, Live Queue & MSP Payment Tracker
 * - Multilingual UI labels & Voice Alerts
 */

(() => {
  let farmers = [];
  let selectedFarmer = null;
  let lastRecommendations = [];
  let lastVoiceRecommendation = null;
  let map = null;
  let markersLayer = null;

  const I18N = {
    en: {
      portal_title: "Farmer Procurement & Virtual Queue Portal",
      portal_sub: "Register, get ML-based centre recommendations, book your virtual token, and listen to alerts in your language.",
      step1: "Farmer Login / Registration",
      step2: "Crop, Quantity & Slot Entry",
      step3: "Smart Centre Recommendation & Map",
      step4: "Live Token & Payment Tracker",
      existing_farmer: "Select Registered Farmer (Quick Demo)",
    },
    hi: {
      portal_title: "किसान फसल खरीद एवं वर्चुअल टोकन पोर्टल",
      portal_sub: "पंजीकरण करें, एआई द्वारा केंद्र सुझाव प्राप्त करें, टोकन बुक करें और अपनी भाषा में वॉयस अलर्ट सुनें।",
      step1: "किसान लॉगिन / पंजीकरण",
      step2: "फसल, मात्रा और स्लॉट दर्ज करें",
      step3: "स्मार्ट केंद्र सुझाव और मानचित्र",
      step4: "लाइव टोकन और एमएसपी भुगतान स्थिति",
      existing_farmer: "पंजीकृत किसान चुनें (डेमो)",
    },
    mr: {
      portal_title: "शेतकरी खरेदी व व्हर्च्युअल टोकन पोर्टल",
      portal_sub: "नोंदणी करा, केंद्र शिफारस पहा, टोकन बुक करा आणि आपल्या भाषेत व्हॉइस सूचना ऐका.",
      step1: "शेतकरी लॉगिन / नोंदणी",
      step2: "पीक, प्रमाण आणि वेळ निवडा",
      step3: "स्मार्ट केंद्र शिफारस व नकाशा",
      step4: "लाइव्ह टोकन व एमएसपी पेमेंट स्थिती",
      existing_farmer: "नोंदणीकृत शेतकरी निवडा",
    },
    pa: {
      portal_title: "ਕਿਸਾਨ ਖਰੀਦ ਅਤੇ ਵਰਚੁਅਲ ਟੋਕਨ ਪੋਰਟਲ",
      portal_sub: "ਰਜਿਸਟਰ ਕਰੋ, ਕੇਂਦਰ ਦੀ ਸਿਫਾਰਸ਼ ਲਓ, ਟੋਕਨ ਬੁੱਕ ਕਰੋ ਅਤੇ ਆਪਣੀ ਭਾਸ਼ਾ ਵਿੱਚ ਆਵਾਜ਼ ਸੁਨੇਹੇ ਸੁਣੋ।",
      step1: "ਕਿਸਾਨ ਲੌਗਇਨ / ਰਜਿਸਟ੍ਰੇਸ਼ਨ",
      step2: "ਫਸਲ, ਮਾਤਰਾ ਅਤੇ ਸਮਾਂ ਦਰਜ ਕਰੋ",
      step3: "ਸਮਾਰਟ ਕੇਂਦਰ ਸਿਫਾਰਸ਼ ਅਤੇ ਨਕਸ਼ਾ",
      step4: "ਲਾਈਵ ਟੋਕਨ ਅਤੇ ਭੁਗਤਾਨ ਸਥਿਤੀ",
      existing_farmer: "ਰਜਿਸਟਰਡ ਕਿਸਾਨ ਚੁਣੋ",
    },
  };

  function applyTranslations(lang) {
    const dict = I18N[lang] || I18N.en;
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const key = el.getAttribute("data-i18n");
      if (dict[key]) el.textContent = dict[key];
    });
  }

  function initMap() {
    map = L.map("centreMap").setView([22.82, 75.85], 10);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
    }).addTo(map);
    markersLayer = L.layerGroup().addTo(map);
  }

  function riskColor(risk) {
    if (risk === "Low") return "#16a34a";
    if (risk === "Medium") return "#d97706";
    return "#dc2626";
  }

  function renderMap(recommendations) {
    if (!map || !markersLayer) return;
    markersLayer.clearLayers();
    const bounds = [];

    if (selectedFarmer) {
      const farmerMarker = L.circleMarker([selectedFarmer.lat, selectedFarmer.lng], {
        radius: 9,
        color: "#1d4ed8",
        fillColor: "#3b82f6",
        fillOpacity: 0.9,
        weight: 2,
      }).bindPopup(`<strong>Farmer: ${selectedFarmer.name}</strong><br/>${selectedFarmer.village}`);
      farmerMarker.addTo(markersLayer);
      bounds.push([selectedFarmer.lat, selectedFarmer.lng]);
    }

    recommendations.forEach((c) => {
      const color = riskColor(c.delay_risk);
      const marker = L.circleMarker([c.lat, c.lng], {
        radius: c.is_recommended ? 13 : 9,
        color: c.is_recommended ? "#14532d" : color,
        fillColor: color,
        fillOpacity: 0.85,
        weight: c.is_recommended ? 3 : 2,
      }).bindPopup(
        `<strong>${c.name}</strong>${c.is_recommended ? " <span class='badge bg-success'>Recommended</span>" : ""}<br/>` +
        `Distance: ${c.distance_km} km<br/>Queue: ${c.active_queue_size} | Wait: ~${c.predicted_wait_minutes} min<br/>` +
        `Delay Risk: <strong>${c.delay_risk}</strong>`
      );
      marker.addTo(markersLayer);
      if (c.is_recommended) marker.openPopup();
      bounds.push([c.lat, c.lng]);
    });

    if (bounds.length > 0) {
      map.fitBounds(bounds, { padding: [30, 30] });
    }
  }

  function renderRecommendations(recommendations) {
    const container = document.getElementById("recommendationsList");
    if (!recommendations.length) {
      container.innerHTML = `<div class="text-muted text-center py-3">No procurement centres found.</div>`;
      return;
    }

    container.innerHTML = recommendations
      .map((c) => {
        const recClass = c.is_recommended ? "sp-centre-recommended" : "";
        const recBadge = c.is_recommended
          ? `<span class="badge text-bg-success ms-2"><i class="bi bi-stars me-1"></i>Best Match (${c.suitability_score}/100)</span>`
          : `<span class="badge text-bg-light text-dark ms-2">Score ${c.suitability_score}/100</span>`;
        const cropWarn = !c.supports_crop
          ? `<span class="badge text-bg-secondary ms-1">Crop not primary</span>`
          : "";
        return `
          <div class="sp-centre-card p-3 ${recClass}">
            <div class="d-flex flex-wrap justify-content-between align-items-start gap-2">
              <div>
                <h6 class="fw-bold mb-1">${c.name} ${recBadge} ${cropWarn}</h6>
                <div class="small text-muted">${c.code} &bull; ${c.district}, ${c.state} &bull; <strong>${c.distance_km} km</strong> away</div>
              </div>
              <span class="badge risk-badge-${c.delay_risk} px-3 py-2">${c.delay_risk} Delay Risk</span>
            </div>
            <div class="row g-2 my-2 small text-center">
              <div class="col-4">
                <div class="p-2 rounded bg-white border">
                  <div class="text-muted">Queue Size</div>
                  <div class="fw-bold">${c.active_queue_size} farmers</div>
                </div>
              </div>
              <div class="col-4">
                <div class="p-2 rounded bg-white border">
                  <div class="text-muted">Predicted Wait</div>
                  <div class="fw-bold text-primary">~${c.predicted_wait_minutes} min</div>
                </div>
              </div>
              <div class="col-4">
                <div class="p-2 rounded bg-white border">
                  <div class="text-muted">Active Counters</div>
                  <div class="fw-bold">${c.active_counters} / ${c.total_counters}</div>
                </div>
              </div>
            </div>
            <div class="d-flex flex-wrap justify-content-between align-items-center gap-2">
              <span class="small text-muted">${c.recommendation_reason}</span>
              <button class="btn btn-sm btn-success fw-semibold book-token-btn" data-centre-id="${c.id}">
                <i class="bi bi-ticket-perforated me-1"></i>Book Slot &amp; Token
              </button>
            </div>
          </div>
        `;
      })
      .join("");

    document.querySelectorAll(".book-token-btn").forEach((btn) => {
      btn.addEventListener("click", () => bookToken(Number(btn.dataset.centreId)));
    });
  }

  function renderTokenDetail(tok) {
    const panel = document.getElementById("activeTokenPanel");
    if (!tok) {
      panel.innerHTML = `<div class="text-muted small">No active token selected.</div>`;
      return;
    }

    const proc = tok.procurement;
    const pay = tok.payment;

    const steps = [
      { label: "Token", done: true },
      { label: "Called", done: ["CALLED", "IN_PROCESS", "COMPLETED"].includes(tok.status) },
      { label: "Weighed", done: Boolean(proc) },
      { label: "MSP Approved", done: Boolean(proc && proc.verification_status === "VERIFIED") },
      { label: "Paid", done: Boolean(pay && pay.payment_status === "SETTLED") },
    ];

    const firstPending = steps.findIndex((s) => !s.done);
    const trackerHtml = steps
      .map((s, idx) => {
        const cls = s.done ? "done" : idx === firstPending ? "active" : "";
        return `
          <div class="sp-tracker-step ${cls}">
            <div class="sp-tracker-dot">${s.done ? "&#10003;" : idx + 1}</div>
            <div style="font-size:0.72rem;" class="fw-semibold">${s.label}</div>
          </div>
        `;
      })
      .join("");

    const mspHtml = proc
      ? `
        <div class="mt-2 p-2 rounded bg-white border small">
          <div><strong>Weighed:</strong> ${proc.weighed_qty_qtl} qtl &bull; <strong>Grade:</strong> ${proc.quality_grade} &bull; <strong>Moisture:</strong> ${proc.moisture_pct}%</div>
          <div><strong>MSP Payout:</strong> ₹${proc.total_amount.toLocaleString("en-IN")} &bull; <strong>Payment:</strong> <span class="badge ${pay?.payment_status === "SETTLED" ? "text-bg-success" : "text-bg-warning"}">${pay?.payment_status || "PENDING"}</span> (${pay?.transaction_ref || ""})</div>
        </div>
      `
      : "";

    panel.innerHTML = `
      <div class="p-3 rounded border bg-light">
        <div class="d-flex justify-content-between align-items-start">
          <div>
            <div class="small text-muted">${tok.centre_name}</div>
            <h5 class="fw-bold mb-0">${tok.token_number}</h5>
            <div class="small">${tok.crop_type} &bull; ${tok.quantity_quintals} qtl &bull; ${tok.slot_window}</div>
          </div>
          <div class="text-end">
            <span class="badge text-bg-dark">${tok.status}</span>
            <div class="mt-1"><span class="badge risk-badge-${tok.delay_risk}">${tok.delay_risk} Risk</span></div>
          </div>
        </div>
        <div class="row g-2 my-2 small text-center">
          <div class="col-6">
            <div class="p-2 bg-white rounded border">
              <div class="text-muted">Queue Position</div>
              <div class="fw-bold fs-6">${tok.queue_position > 0 ? "#" + tok.queue_position : "Processed"}</div>
            </div>
          </div>
          <div class="col-6">
            <div class="p-2 bg-white rounded border">
              <div class="text-muted">Predicted Wait</div>
              <div class="fw-bold fs-6 text-primary">${tok.status === "COMPLETED" ? "Done" : "~" + tok.predicted_wait_minutes + " min"}</div>
            </div>
          </div>
        </div>
        <div class="d-flex justify-content-between mt-2">${trackerHtml}</div>
        ${mspHtml}
        <div class="mt-2 d-flex gap-2">
          <button id="speakActiveTokenBtn" class="btn btn-sm btn-outline-success flex-grow-1">
            <i class="bi bi-volume-up-fill me-1"></i>Listen in Selected Language
          </button>
        </div>
      </div>
    `;

    document.getElementById("speakActiveTokenBtn").addEventListener("click", () => {
      if (proc && pay) {
        window.SmartVoice.speakEvent({
          event: "payment",
          token_number: tok.token_number,
          amount: proc.total_amount,
          payment_status: pay.payment_status,
        });
      } else {
        window.SmartVoice.speakEvent({
          event: "token_status",
          token_number: tok.token_number,
          centre_name: tok.centre_name,
          queue_position: tok.queue_position,
          wait_minutes: tok.predicted_wait_minutes,
          delay_risk: tok.delay_risk,
        });
      }
    });
  }

  async function loadFarmers(selectId = null) {
    const res = await fetch("/api/farmers");
    farmers = await res.json();
    const sel = document.getElementById("farmerSelect");
    sel.innerHTML = farmers
      .map(
        (f) =>
          `<option value="${f.id}">${f.name} (${f.village}, ${f.district}) — ${f.preferred_language.toUpperCase()}</option>`
      )
      .join("");
    if (selectId) sel.value = String(selectId);
    selectedFarmer = farmers.find((f) => f.id === Number(sel.value)) || farmers[0] || null;
    if (selectedFarmer) {
      const langSel = document.getElementById("globalLangSelect");
      if (langSel) langSel.value = selectedFarmer.preferred_language;
      applyTranslations(selectedFarmer.preferred_language);
      await loadFarmerTokens();
      await runRecommendation(false);
    }
  }

  async function loadFarmerTokens() {
    if (!selectedFarmer) return;
    const res = await fetch(`/api/tokens?farmer_id=${selectedFarmer.id}`);
    const tokens = await res.json();
    const list = document.getElementById("farmerTokensList");
    if (!tokens.length) {
      list.innerHTML = `<div class="text-muted py-2">No tokens booked yet for ${selectedFarmer.name}.</div>`;
      renderTokenDetail(null);
      return;
    }
    list.innerHTML = tokens
      .slice(0, 5)
      .map(
        (t) => `
        <button type="button" class="list-group-item list-group-item-action d-flex justify-content-between align-items-center px-1 select-token-item" data-token="${t.token_number}">
          <span><strong>${t.token_number}</strong> &bull; ${t.crop_type} (${t.quantity_quintals}q)</span>
          <span class="badge ${t.status === "COMPLETED" ? "text-bg-success" : "text-bg-secondary"}">${t.status}</span>
        </button>
      `
      )
      .join("");
    document.querySelectorAll(".select-token-item").forEach((el) => {
      el.addEventListener("click", async () => {
        const r = await fetch(`/api/tokens/${encodeURIComponent(el.dataset.token)}`);
        if (r.ok) renderTokenDetail(await r.json());
      });
    });
    renderTokenDetail(tokens[0]);
  }

  async function runRecommendation(speakResult = true) {
    if (!selectedFarmer) return;
    const payload = {
      lat: selectedFarmer.lat,
      lng: selectedFarmer.lng,
      crop_type: document.getElementById("cropType").value,
      quantity_quintals: Number(document.getElementById("cropQty").value || 20),
      language: window.SmartVoice.getLang(),
      farmer_name: selectedFarmer.name,
    };
    const res = await fetch("/api/recommend", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    lastRecommendations = data.recommendations || [];
    lastVoiceRecommendation = data.voice_alert || null;
    renderRecommendations(lastRecommendations);
    renderMap(lastRecommendations);
    if (speakResult && lastVoiceRecommendation) {
      window.SmartVoice.speak(lastVoiceRecommendation.text, lastVoiceRecommendation.language);
    }
  }

  async function bookToken(centreId) {
    if (!selectedFarmer) return;
    const payload = {
      farmer_id: selectedFarmer.id,
      centre_id: centreId,
      crop_type: document.getElementById("cropType").value,
      quantity_quintals: Number(document.getElementById("cropQty").value || 20),
      slot_date: document.getElementById("slotDate").value,
      slot_window: document.getElementById("slotWindow").value,
    };
    const res = await fetch("/api/tokens", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) {
      window.SmartVoice.showToast(data.error || "Token booking failed", "danger");
      return;
    }
    window.SmartVoice.showToast(`Booked Token ${data.token.token_number}!`, "success");
    renderTokenDetail(data.token);
    await loadFarmerTokens();
    await runRecommendation(false);
    if (data.voice_alert) {
      window.SmartVoice.speak(data.voice_alert.text, window.SmartVoice.getLang());
    }
  }

  document.addEventListener("DOMContentLoaded", async () => {
    const today = new Date().toISOString().split("T")[0];
    document.getElementById("slotDate").value = today;

    initMap();
    await loadFarmers();

    
// Add Another Crop functionality
const cropsContainer = document.getElementById("farmerCropsContainer");
const addCropBtn = document.getElementById("addCropBtn");

if (addCropBtn && cropsContainer) {
  addCropBtn.addEventListener("click", () => {
    const row = document.createElement("div");

    row.className = "row g-2 mb-2 farmer-crop-row";

    row.innerHTML = `
      <div class="col-5">
        <input type="text"
          class="form-control form-control-sm"
          name="crop_name[]"
          placeholder="Crop Name">
      </div>

      <div class="col-4">
        <input type="number"
          min="0.01"
          step="0.01"
          class="form-control form-control-sm"
          name="cultivated_area[]"
          placeholder="Area">
      </div>

      <div class="col-3">
        <select class="form-select form-select-sm"
          name="area_unit[]">
          <option value="acres">Acres</option>
          <option value="hectares">Hectares</option>
          <option value="bigha">Bigha</option>
        </select>
      </div>
    `;

    cropsContainer.appendChild(row);
  });
}


    document.getElementById("farmerSelect").addEventListener("change", async (e) => {
      selectedFarmer = farmers.find((f) => f.id === Number(e.target.value)) || null;
      if (selectedFarmer) {
        const langSel = document.getElementById("globalLangSelect");
        if (langSel) langSel.value = selectedFarmer.preferred_language;
        applyTranslations(selectedFarmer.preferred_language);
        await loadFarmerTokens();
        await runRecommendation(false);
      }
    });

    document.getElementById("registerFarmerForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      registerFarmerForm
    });

    document.getElementById("recommendForm").addEventListener("submit", (e) => {
      e.preventDefault();
      runRecommendation(true);
    });

    document.getElementById("speakRecBtn").addEventListener("click", () => {
      if (lastVoiceRecommendation) {
        window.SmartVoice.speakEvent({
          event: "recommendation",
          farmer_name: selectedFarmer?.name || "Farmer",
          centre_name: lastRecommendations[0]?.name || "",
          wait_minutes: lastRecommendations[0]?.predicted_wait_minutes || 15,
          delay_risk: lastRecommendations[0]?.delay_risk || "Low",
        });
      }
    });

    document.getElementById("tokenSearchBtn").addEventListener("click", async () => {
      const code = document.getElementById("tokenSearchInput").value.trim();
      if (!code) return;
      const res = await fetch(`/api/tokens/${encodeURIComponent(code)}`);
      if (!res.ok) {
        window.SmartVoice.showToast("Token not found", "warning");
        return;
      }
      renderTokenDetail(await res.json());
    });

    document.getElementById("refreshTokensBtn").addEventListener("click", loadFarmerTokens);

    document.addEventListener("smartprocure:langchange", (e) => {
      applyTranslations(e.detail);
    });
  });
})();
