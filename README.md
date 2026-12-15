# SMARTPROCURE
**A Data-Driven Platform for Agricultural Procurement, Queue Management and Multilingual Farmer Assistance**

SmartProcure is an integrated full-stack + machine learning prototype built to eliminate unpredictable waiting times at agricultural procurement centres (MSP centres / APMC mandis). It unifies:

1. **Farmer Portal (`/farmer`)**: Farmer registration, crop & quantity entry, ML-powered Smart Centre Recommendation on an interactive **Leaflet + OpenStreetMap**, virtual token booking, live queue tracking, MSP payment tracking, and **Multilingual Voice Assistance** (`English`, `हिन्दी`, `मराठी`, `ਪੰਜਾਬੀ`).
2. **Procurement Officer Dashboard (`/officer`)**: Live queue management, active counter controls (with real-time ML queue recalculation), farmer verification, weighment & moisture/quality grading (`Grade A/B/C/Rejected`), automated MSP payout calculation, and DBT payment settlement.
3. **ML & Data Science Engine (`ml/`)**:
   - **Waiting-Time Prediction**: `RandomForestRegressor` (Scikit-learn) trained on queue size, active counters, capacity, service time, crop type, quantity, hour of day, and peak-season flag.
   - **Delay-Risk Classification**: `RandomForestClassifier` predicting `Low`, `Medium`, or `High` congestion risk with probabilities.
   - **Analytics & Evaluation (`/analytics`)**: Interactive **Plotly** charts, Matplotlib model evaluation plot, and a live What-If Waiting-Time Simulator.
4. **Database Support (MySQL 8.0 & Zero-Setup SQLite)**:
   - Ships with complete MySQL 8.0 DDL in `sql/schema.sql` and automatic SQLite fallback (`instance/smartprocure.db`) for instant local demo.

---

## Project Structure

```text
smartprocure/
├── app.py                     # Flask application factory & REST API
├── config.py                  # SQLite / MySQL 8.0 config, MSP rates, languages
├── database.py                # SQLAlchemy ORM models (6 tables)
├── seed_data.py               # Realistic seeded mandis, farmers, queue & history
├── sql/
│   └── schema.sql             # MySQL 8.0 database schema
├── ml/
│   ├── generate_dataset.py    # Operational mandi dataset generator (Pandas/NumPy)
│   ├── train_models.py        # Random Forest training, metrics & Matplotlib plots
│   └── ml_engine.py           # Runtime inference engine
├── services/
│   ├── recommender.py         # Haversine + ML Smart Centre Recommendation engine
│   └── tts_service.py         # Multilingual voice templates + gTTS audio synthesis
├── templates/                 # Bootstrap 5 UI (Overview, Farmer, Officer, Analytics)
├── static/
│   ├── css/style.css
│   └── js/                    # voice.js, farmer.js, officer.js, analytics.js
└── tests/
    └── test_smartprocure.py   # End-to-end pytest suite
```

---

## Quick Start (Windows PowerShell)

### 1. Create Virtual Environment & Install Dependencies
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. (Optional) Generate Dataset & Train ML Models Manually
*(Note: `app.py` automatically generates the dataset and trains the Random Forest models on first startup if `ml/artifacts/` is empty.)*
```powershell
python -m ml.train_models
```

### 3. Run the Application (Default SQLite Mode)
```powershell
python app.py
```
Open **http://127.0.0.1:5000** in your browser.

### 4. Switch to MySQL 8.0 (Optional)
1. Run `sql/schema.sql` in MySQL Workbench or MySQL CLI (`mysql -u root -p < sql/schema.sql`).
2. Copy `.env.example` to `.env` and update:
   ```env
   SMARTPROCURE_DB_MODE=mysql
   MYSQL_HOST=127.0.0.1
   MYSQL_PORT=3306
   MYSQL_USER=root
   MYSQL_PASSWORD=your_password
   MYSQL_DATABASE=smartprocure
   ```
3. Restart `python app.py` — tables will auto-seed on first run.

### 5. Run Automated Tests
```powershell
pytest -v
```
