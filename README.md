# SmogNet

SmogNet is an integrated environmental monitoring application using FastAPI, SQLAlchemy,
existing AI agents, a persistent database, and a responsive browser dashboard.

## Local startup

PowerShell:
```powershell
.\start_smognet.ps1
```

Or run services manually:
```powershell
.\venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
.\venv\Scripts\python.exe -m http.server 5500 --directory frontend
.\venv\Scripts\python.exe -m streamlit run dashboard/app.py --server.port 8501
```

URLs:
- Frontend: http://127.0.0.1:5500
- API: http://127.0.0.1:8000
- API docs: http://127.0.0.1:8000/docs
- Streamlit: http://127.0.0.1:8501

## Database

SQLite is the safe default and requires no PostgreSQL installation:
`DATABASE_URL=sqlite:///./smognet.db`

For PostgreSQL:
```powershell
docker compose up -d postgres
copy .env.example .env
```
Set `DATABASE_URL=postgresql+psycopg://smognet:smognet@localhost:5432/smognet`.
Install `psycopg[binary]` if using PostgreSQL.

## API and data

The FastAPI backend provides health, city, history, dashboard, alert, forecast, risk,
ingestion, upload, authentication, and admin endpoints. API responses use:
`{ "success": true, "message": "...", "data": ... }`.

Initial readings are clearly marked `SIMULATED DATA` and use a fixed seed. Upload CSV
files with `city`, `timestamp`, and pollutant columns such as `pm25`, `pm10`, `no2`,
`so2`, `CO`, or `NH3`.

## AI transparency

- Monitoring uses rolling city baselines and Z-scores.
- Source classification is documented rule-based attribution, not a supervised model.
- Risk uses deterministic environmental AQI scaling and is not an individual medical risk estimate.
- Forecasts below sufficient trained-history thresholds use a labeled linear baseline.

## Tests

```powershell
.\venv\Scripts\python.exe -m pip install pytest
.\venv\Scripts\python.exe -m pytest -q
```

## Local administrator access

The first account registered in an empty user database is assigned the Admin role.
Later registrations are regular users. To promote an existing account in the local
database, run this from the project directory:

```powershell
.\venv\Scripts\python.exe .\scripts\promote_admin.py
```

Enter the existing account email and confirm by typing `YES`. Then sign in again
through the dashboard so the browser receives a fresh authenticated session. The
command updates the persisted role and does not bypass API authorization.

Authentication uses opaque, random server-side sessions stored in the database.
The session cookie is HTTP-only; a separate session-bound CSRF cookie/header pair
protects state-changing requests. For local HTTP, use `SESSION_COOKIE_SECURE=false`
and `SESSION_COOKIE_SAMESITE=lax`. For a frontend hosted on a different site, use
HTTPS with `SESSION_COOKIE_SECURE=true` and `SESSION_COOKIE_SAMESITE=none`, and set
`ALLOWED_ORIGINS` to the exact frontend origin.

![Python](https://img.shields.io/badge/Python-3.9%2B-blue)
![Streamlit](https://img.shields.io/badge/UI-Streamlit-FF4B4B)
![Status](https://img.shields.io/badge/Status-Production--Ready-success)

SmogNet is an end-to-end multi-agent artificial intelligence system designed to monitor, classify, and alert populations regarding air quality anomalies. Developed specifically for real-time analysis of multi-pollutant datasets (e.g., Pakistan Air Quality Pollutant Concentrations) for the UET Mardan SmogNet Datathon.

---

## 🧠 System Architecture

SmogNet utilizes a distributed, asynchronous agentic architecture coordinated by a central Supervisor Agent.

```mermaid
graph TD
    A[Raw Sensor Data] -->|Preprocessed CSV| B(Supervisor Agent)
    B -->|Triggers| C[Monitoring Agent]
    C -->|Z-Scores| D[Classification Agent]
    D -->|Pollution Source| E[Risk Assessment Agent]
    E -->|Risk Score| F[Alert Generation Agent]
    F -->|Public Alert NLP| G[Visualization Agent]
    G -->|Payload| H((Streamlit Dashboard))
```

## 📂 Modular Structure

- `agents/`: Independent AI modules (`supervisor_agent`, `monitoring_agent`, `classification_agent`, `risk_agent`, `alert_agent`, `visualization_agent`).
- `dashboard/`: Streamlit UI (`app.py`, `visualizations.py`).
- `utils/`: Data cleaning pipelines (`preprocess.py`).
- `data/`: Dataset storage (`raw_data.csv`, `cleaned_data.csv`).
- `config.py`: Global hyperparameter and filepath configurations.

## 🚀 Setup & Execution Instructions

### 1. Installation
Clone the repository and install the required dependencies:
```bash
pip install -r requirements.txt
```

### 2. Prepare Data
Download the Kaggle dataset and place it in the `data/` directory named as `raw_data.csv`.
*(Note: If no data is provided, the system will automatically fallback to a near real-time synthetic simulation for demonstration purposes).*

### 3. Run the Preprocessing Pipeline (Optional)
To manually clean the data, impute missing values, and handle negative outliers:
```bash
python utils/preprocess.py
```

### 4. Launch the Dashboard
Start the full end-to-end pipeline and visualizer:
```bash
streamlit run dashboard/app.py
```

## 🧪 Testing Instructions
Each agent module contains a standalone `__main__` execution block for isolated testing. For example, to test the source classification rules in isolation:
```bash
python agents/classification_agent.py
```

## 📊 Sample Outputs

**Example Public Health Alert (NLP Output):**
> *A HAZARDOUS air quality alert is currently in effect for Lahore. Current monitoring patterns suggest this is largely caused by crop burning. This environment poses a significant health risk to the entire population. Keep your windows closed to prevent dense smoke from entering your home. Avoid outdoor exercise until the smoke clears.*

## 🌟 Use Cases
This codebase is strictly optimized for:
- **UET Mardan SmogNet Datathon** submissions
- Academic demonstrations of Multi-Agent Systems
- Scalable smart-city infrastructure research
