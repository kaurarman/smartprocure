
/**
 * SmartProcure Multilingual Voice & Toast Helper
 * Supports Web Speech API + Flask /api/tts MP3 synthesis.
 * Ensures only ONE voice plays at a time.
 */

window.SmartVoice = (() => {
  const SPEECH_CODES = {
    en: "en-IN",
    hi: "hi-IN",
    mr: "mr-IN",
    pa: "pa-IN",
  };

  let currentAudio = null;
  let currentUtterance = null;
  let requestId = 0;

  function getLang() {
    const sel = document.getElementById("globalLangSelect");
    return sel ? sel.value : "hi";
  }

  function setStatus(msg) {
    const el = document.getElementById("voiceStatusText");
    if (el) el.textContent = msg;
  }

  function stopCurrentVoice() {
    // Invalidate any pending API response
    requestId++;

    // Stop browser speech
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }

    // Stop MP3 audio
    if (currentAudio) {
      currentAudio.pause();
      currentAudio.currentTime = 0;
      currentAudio.onended = null;
      currentAudio.onerror = null;
      currentAudio = null;
    }

    currentUtterance = null;
    setStatus("Voice Ready");
  }

  function showToast(message, variant = "success") {
    const toastEl = document.getElementById("spToast");
    const bodyEl = document.getElementById("spToastBody");

    if (!toastEl || !bodyEl) return;

    toastEl.className =
      `toast align-items-center border-0 shadow text-bg-${variant}`;

    bodyEl.textContent = message;

    const toast = bootstrap.Toast.getOrCreateInstance(toastEl, {
      delay: 3800,
    });

    toast.show();
  }

  async function speak(text, langOverride = null) {
    if (!text) return;

    // Stop everything before starting another voice
    stopCurrentVoice();

    // Identify this particular speech request
    const myRequestId = requestId;

    const lang = langOverride || getLang();
    const speechCode = SPEECH_CODES[lang] || "hi-IN";

    setStatus(`Speaking (${lang.toUpperCase()})...`);

    const banner = document.getElementById("voiceTranscriptText");
    if (banner) banner.textContent = text;

    // 1. Try browser speech synthesis
    if ("speechSynthesis" in window) {
      try {
        const voices = window.speechSynthesis.getVoices() || [];

        const matched = voices.find((v) =>
          v.lang.toLowerCase().startsWith(lang.toLowerCase())
        );

        if (matched) {
          const utter = new SpeechSynthesisUtterance(text);

          currentUtterance = utter;
          utter.lang = speechCode;
          utter.voice = matched;
          utter.rate = 0.95;

          utter.onend = () => {
            if (myRequestId === requestId) {
              currentUtterance = null;
              setStatus("Voice Ready");
            }
          };

          utter.onerror = () => {
            if (myRequestId === requestId) {
              currentUtterance = null;
              setStatus("Voice Ready");
            }
          };

          window.speechSynthesis.speak(utter);
          return;
        }
      } catch (e) {
        console.warn("Browser speech unavailable:", e);
      }
    }

    // 2. Use backend gTTS MP3
    try {
      const resp = await fetch("/api/tts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          text,
          language: lang,
        }),
      });

      if (!resp.ok) {
        throw new Error("TTS request failed");
      }

      const data = await resp.json();

      // Ignore outdated API responses
      if (myRequestId !== requestId) return;

      if (data.audio_url) {
        const audio = new Audio(data.audio_url);
        currentAudio = audio;

        audio.onended = () => {
          if (myRequestId === requestId) {
            currentAudio = null;
            setStatus("Voice Ready");
          }
        };

        audio.onerror = () => {
          if (myRequestId === requestId) {
            currentAudio = null;
            setStatus("Voice Ready");
          }
        };

        await audio.play();
        return;
      }
    } catch (e) {
      console.error("Voice playback error:", e);
    }

    if (myRequestId === requestId) {
      setStatus("Voice Ready");
    }
  }

  async function speakEvent(payload) {
    const lang = payload.language || getLang();

    try {
      const resp = await fetch("/api/tts/alert-text", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          ...payload,
          language: lang,
        }),
      });

      if (!resp.ok) {
        throw new Error("Alert text request failed");
      }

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

  function stop() {
    stopCurrentVoice();
  }

  document.addEventListener("DOMContentLoaded", () => {
    const savedLang = localStorage.getItem("smartprocure_lang");
    const sel = document.getElementById("globalLangSelect");

    if (sel && savedLang) {
      sel.value = savedLang;
    }

    if (sel) {
      sel.addEventListener("change", () => {
        stopCurrentVoice();

        localStorage.setItem("smartprocure_lang", sel.value);

        document.dispatchEvent(
          new CustomEvent("smartprocure:langchange", {
            detail: sel.value,
          })
        );
      });
    }
  });

  return {
    getLang,
    speak,
    speakEvent,
    showToast,
    stop,
  };
})();
Toast };
})();
