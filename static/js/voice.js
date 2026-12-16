
/**
 * SmartProcure Multilingual Voice & Toast Helper
 * English/Hindi: Browser speech when exact voice is available, otherwise gTTS.
 * Marathi/Punjabi: Backend gTTS only.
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
    // Invalidate all pending requests
    requestId++;

    // Stop browser speech
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }

    // Stop existing MP3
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

    // Stop every previous voice before starting
    stopCurrentVoice();

    const myRequestId = requestId;
    const lang = langOverride || getLang();
    const speechCode = SPEECH_CODES[lang] || "hi-IN";

    setStatus(`Speaking (${lang.toUpperCase()})...`);

    const banner = document.getElementById("voiceTranscriptText");
    if (banner) banner.textContent = text;

    // Browser speech is permitted ONLY for English and Hindi
    if (
      (lang === "en" || lang === "hi") &&
      "speechSynthesis" in window
    ) {
      try {
        const voices = window.speechSynthesis.getVoices() || [];

        const matched = voices.find(
          (voice) =>
            voice.lang.toLowerCase() === speechCode.toLowerCase()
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
      } catch (error) {
        console.warn("Browser speech unavailable:", error);
      }
    }

    // Marathi, Punjabi, and browser fallback use backend gTTS
    try {
      const resp = await fetch("/api/tts", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          text: text,
          language: lang,
        }),
      });

      if (!resp.ok) {
        throw new Error("TTS request failed");
      }

      const data = await resp.json();

      // Ignore an outdated response
      if (myRequestId !== requestId) return;

      if (!data.audio_url) {
        throw new Error("No audio URL returned by server");
      }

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

    } catch (error) {
      console.error("Voice playback error:", error);

      if (myRequestId === requestId) {
        currentAudio = null;
        currentUtterance = null;
        setStatus("Voice Ready");
      }
    }
  }

  async function speakEvent(payload) {
    // Stop current playback and invalidate older alert requests
    stopCurrentVoice();

    const myRequestId = requestId;
    const lang = payload.language || getLang();

    try {
      const resp = await fetch("/api/tts/alert-text", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          ...payload,
          language: lang,
        }),
      });

      if (!resp.ok) {
        throw new Error("Alert text request failed");
      }

      const data = await resp.json();

      // Do not play an older alert
      if (myRequestId !== requestId) return "";

      if (data.text) {
        await speak(data.text, lang);
        return data.text;
      }

    } catch (error) {
      console.error("Voice alert error:", error);

      if (myRequestId === requestId) {
        showToast("Could not generate voice alert", "warning");
      }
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
