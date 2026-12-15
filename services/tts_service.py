"""Multilingual Text-to-Speech and farmer voice message templates."""

import hashlib
from pathlib import Path
from config import Config


def build_voice_alert(
    *,
    event: str,
    lang: str = "hi",
    farmer_name: str = "",
    token_number: str = "",
    centre_name: str = "",
    queue_position: int = 0,
    wait_minutes: float = 0.0,
    delay_risk: str = "Low",
    amount: float = 0.0,
    payment_status: str = "",
) -> dict:
    """Create localized voice alert copy for English, Hindi, Marathi, and Punjabi."""
    lang = lang if lang in Config.SUPPORTED_LANGUAGES else "hi"
    risk_map = {
        "en": {"Low": "Low", "Medium": "Medium", "High": "High"},
        "hi": {"Low": "कम", "Medium": "मध्यम", "High": "अधिक"},
        "mr": {"Low": "कमी", "Medium": "मध्यम", "High": "जास्त"},
        "pa": {"Low": "ਘੱਟ", "Medium": "ਦਰਮਿਆਨਾ", "High": "ਜ਼ਿਆਦਾ"},
    }
    risk_local = risk_map[lang].get(delay_risk, delay_risk)
    wait_int = int(round(wait_minutes))

    if event == "recommendation":
        templates = {
            "en": (
                f"Hello {farmer_name}. Recommended centre is {centre_name}. "
                f"Estimated waiting time is {wait_int} minutes with {risk_local} congestion risk."
            ),
            "hi": (
                f"नमस्ते {farmer_name}। आपके लिए सबसे उपयुक्त केंद्र {centre_name} है। "
                f"अनुमानित प्रतीक्षा समय {wait_int} मिनट है और भीड़ का जोखिम {risk_local} है।"
            ),
            "mr": (
                f"नमस्कार {farmer_name}. आपल्यासाठी सर्वोत्तम केंद्र {centre_name} आहे. "
                f"अंदाजित प्रतीक्षा वेळ {wait_int} मिनिटे असून गर्दीचा धोका {risk_local} आहे."
            ),
            "pa": (
                f"ਸਤ ਸ੍ਰੀ ਅਕਾਲ {farmer_name}। ਤੁਹਾਡੇ ਲਈ ਸਭ ਤੋਂ ਵਧੀਆ ਕੇਂਦਰ {centre_name} ਹੈ। "
                f"ਅੰਦਾਜ਼ਨ ਉਡੀਕ ਸਮਾਂ {wait_int} ਮਿੰਟ ਹੈ ਅਤੇ ਭੀੜ ਦਾ ਖਤਰਾ {risk_local} ਹੈ।"
            ),
        }
    elif event == "payment":
        templates = {
            "en": (
                f"Update for token {token_number}. Procurement verified. "
                f"MSP amount rupees {amount:.0f} is {payment_status}."
            ),
            "hi": (
                f"टोकन {token_number} का अपडेट। फसल खरीद सत्यापित हो गई है। "
                f"एमएसपी राशि {amount:.0f} रुपये की स्थिति {payment_status} है।"
            ),
            "mr": (
                f"टोकन {token_number} साठी माहिती. खरेदी पडताळणी पूर्ण झाली आहे. "
                f"एमएसपी रक्कम {amount:.0f} रुपये स्थिती {payment_status} आहे."
            ),
            "pa": (
                f"ਟੋਕਨ {token_number} ਲਈ ਜਾਣਕਾਰੀ। ਖਰੀਦ ਦੀ ਪੁਸ਼ਟੀ ਹੋ ਗਈ ਹੈ। "
                f"ਐਮਐਸਪੀ ਰਕਮ {amount:.0f} ਰੁਪਏ ਦੀ ਸਥਿਤੀ {payment_status} ਹੈ।"
            ),
        }
    else:  # token_status / default
        templates = {
            "en": (
                f"Token {token_number} at {centre_name}. Queue position is {queue_position}. "
                f"Estimated waiting time is {wait_int} minutes. Congestion risk is {risk_local}."
            ),
            "hi": (
                f"{centre_name} के लिए आपका टोकन नंबर {token_number} है। "
                f"कतार में आपका स्थान {queue_position} है। अनुमानित प्रतीक्षा समय {wait_int} मिनट है "
                f"और भीड़ का जोखिम {risk_local} है।"
            ),
            "mr": (
                f"{centre_name} साठी तुमचा टोकन क्रमांक {token_number} आहे. "
                f"रांगेत तुमचा क्रमांक {queue_position} आहे. अंदाजित प्रतीक्षा वेळ {wait_int} मिनिटे असून "
                f"गर्दीचा धोका {risk_local} आहे."
            ),
            "pa": (
                f"{centre_name} ਲਈ ਤੁਹਾਡਾ ਟੋਕਨ ਨੰਬਰ {token_number} ਹੈ। "
                f"ਕਤਾਰ ਵਿੱਚ ਤੁਹਾਡਾ ਸਥਾਨ {queue_position} ਹੈ। ਅੰਦਾਜ਼ਨ ਉਡੀਕ ਸਮਾਂ {wait_int} ਮਿੰਟ ਹੈ "
                f"ਅਤੇ ਭੀੜ ਦਾ ਖਤਰਾ {risk_local} ਹੈ।"
            ),
        }

    return {
        "language": lang,
        "speech_code": Config.SUPPORTED_LANGUAGES[lang]["speech_code"],
        "text": templates[lang],
    }


def synthesize_audio_file(text: str, lang: str, cache_dir: Path) -> str | None:
    """Optionally synthesize MP3 via gTTS; returns relative static path or None if offline/unavailable."""
    try:
        from gtts import gTTS  # type: ignore

        cache_dir.mkdir(parents=True, exist_ok=True)
        gtts_code = Config.SUPPORTED_LANGUAGES.get(lang, Config.SUPPORTED_LANGUAGES["hi"])["gtts_code"]
        digest = hashlib.sha256(f"{gtts_code}:{text}".encode("utf-8")).hexdigest()[:16]
        filename = f"alert_{gtts_code}_{digest}.mp3"
        out_path = cache_dir / filename
        if not out_path.exists():
            tts = gTTS(text=text, lang=gtts_code, slow=False)
            tts.save(str(out_path))
        return f"/static/tts_cache/{filename}"
    except Exception:
        return None
