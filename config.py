"""Application configuration for SmartProcure."""

import os
from pathlib import Path
from dotenv import load_dotenv
from urllib.parse import quote_plus

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Config:
    """Centralized configuration supporting SQLite (zero-setup) and MySQL 8.0."""

    SECRET_KEY = os.getenv("SECRET_KEY", "smartprocure-dev-secret-2026")
    DB_MODE = os.getenv("SMARTPROCURE_DB_MODE", "sqlite").lower()

    INSTANCE_DIR = BASE_DIR / "instance"
    INSTANCE_DIR.mkdir(parents=True, exist_ok=True)

    MYSQL_HOST = os.getenv("MYSQL_HOST", "127.0.0.1")
    MYSQL_PORT = os.getenv("MYSQL_PORT", "3306")
    MYSQL_USER = os.getenv("MYSQL_USER", "root")
    MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
    MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "smartprocure")

    if os.getenv("DATABASE_URL"):
        SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL")
    elif DB_MODE == "mysql":
        SQLALCHEMY_DATABASE_URI = (
            f"mysql+pymysql://{MYSQL_USER}:{quote_plus(MYSQL_PASSWORD)}"
            f"@{MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DATABASE}?charset=utf8mb4"
        )
    else:
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{(INSTANCE_DIR / 'smartprocure.db').as_posix()}"

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    DATA_DIR = BASE_DIR / "data"
    ML_ARTIFACTS_DIR = BASE_DIR / "ml" / "artifacts"
    CHARTS_DIR = BASE_DIR / "static" / "charts"
    TTS_CACHE_DIR = BASE_DIR / "static" / "tts_cache"

    # 2025-26 / 2026-27 indicative MSP rates (INR per Quintal)
    MSP_RATES = {
        "Wheat": 2425.0,
        "Paddy": 2320.0,
        "Soybean": 4892.0,
        "Gram": 5650.0,
        "Mustard": 5950.0,
        "Cotton": 7121.0,
    }

    SUPPORTED_LANGUAGES = {
        "en": {"name": "English", "speech_code": "en-IN", "gtts_code": "en"},
        "hi": {"name": "हिन्दी (Hindi)", "speech_code": "hi-IN", "gtts_code": "hi"},
        "mr": {"name": "मराठी (Marathi)", "speech_code": "mr-IN", "gtts_code": "mr"},
        "pa": {"name": "ਪੰਜਾਬੀ (Punjabi)", "speech_code": "pa-IN", "gtts_code": "pa"},
    }
