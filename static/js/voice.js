/**
 * SmartProcure Multilingual Voice & Toast Helper
 * Supports Web Speech API (offline/instant) + optional Flask /api/tts MP3 synthesis.
 */

window.SmartVoice = (() => {
  const SPEECH_CODES = {
    en: "en-IN",
    hi: "hi-IN",
    mr: "mr-IN",
    pa: "pa-IN",
  };

  let currentAudio = null;

  function getLang() {
    const sel = document.getElementById("globalLangSelect");
    return sel ? sel.value : "hi";
  }

  function setStatus(msg) {
    const el = document.getElementById("voiceStatusText");
    if (el) el.textContent = msg;
  }

  function showToast(message, variant = "success") {
    const toastEl = document.getElementById("spToast");
    const bodyEl = document.getElementById("spToastBody");
    if (!toastEl || !bodyEl) return;
    toastEl.className = `toast align-items-center border-0 shadow text-bg-${variant}`;
    bodyEl.textContent = message;
    const toast = bootstrap.Toast.getOrCreateInstance(toastEl, { delay: 3800 });
    toast.show();
  }

  async function speak(text, langOverride = null) {
    if (!text) return;
    const lang = langOverride || getLang();
    const speechCode = SPEECH_CODES[lang] || "hi-IN";
    setStatus(`Speaking (${lang.toUpperCase()})...`);

    const banner = document.getElementById("voiceTranscriptText");
    if (banner) banner.textContent = text;

    // 1. Try browser Web Speech API first for zero-latency speech
    if ("speechSynthesis" in window) {
      try {
        window.speechSynthesis.cancel();
        const utter = new SpeechSynthesisUtterance(text);
        utter.lang = speechCode;
        utter.rate = 0.95;
        const voices = window.speechSynthesis.getVoices() || [];
        const matched = voices.find((v) => v.lang.toLowerCase().startsWith(lang));
        if (matched) utter.voice = matched;
        utter.onend = () => setStatus("Voice Ready");
        utter.onerror = () => setStatus("Voice Ready");
        window.speechSynthesis.speak(utter);
        if (matched) return;
      } catch (e) {
        // Fallback below
      }
    }

    // 2. Try backend gTTS MP3 synthesis if online
    try {
      const resp = await fetch("/api/tts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text, language: lang }),
      });
      const data = await resp.json();
      if (data.audio_url) {
        if (currentAudio) currentAudio.pause();
        currentAudio = new Audio(data.audio_url);
        currentAudio.onended = () => setStatus("Voice Ready");
        await currentAudio.play();
        return;
      }
    } catch (e) {
      // Ignore network errors
    }
    setStatus("Voice Ready");
  }

  async function speakEvent(payload) {
    const lang = payload.language || getLang();
    try {
      const resp = await fetch("/api/tts/alert-text", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...payload, language: lang }),
      });
      const data = await resp.json();
      if (data.text) {
        await speak(data.text, lang);
        return data.text;
      }
    } catch (e) {
      showToast("Could not generate voice alert", "warning");
    }
    return "";
  }

  document.addEventListener("DOMContentLoaded", () => {
    const savedLang = localStorage.getItem("smartprocure_lang");
    const sel = document.getElementById("globalLangSelect");
    if (sel && savedLang) sel.value = savedLang;
    if (sel) {
      sel.addEventListener("change", () => {
        localStorage.setItem("smartprocure_lang", sel.value);
        document.dispatchEvent(new CustomEvent("smartprocure:langchange", { detail: sel.value }));
      });
    }
  });

  return { getLang, speak, speakEvent, showToast };
})();
