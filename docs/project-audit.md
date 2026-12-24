# SmogNet Project Audit

## Existing features
- FastAPI entry point and static frontend serving
- Reproducible synthetic city data service
- Monitoring, classification, risk, alert, visualization, and supervisor agents
- CSV preprocessing utilities
- Streamlit dashboard
- Frontend dashboard for overview, cities, alerts, and forecasts

## Missing features found
- No persistent database or migrations
- Duplicate synthetic dashboard service instead of agent integration
- Random/unsupported risk scoring
- Limited API coverage and inconsistent response handling
- Authentication, authorization, CSV ingestion, and alert persistence absent
- Frontend did not distinguish synthetic and real data

## Existing bugs and risks
- Synthetic values were generated independently on each API call
- Risk assessment used `np.random.uniform`
- CORS allowed every origin
- Password handling and secure sessions were absent
- No duplicate-reading protection
- Several dashboard and documentation paths implied nonexistent modules

## Implemented upgrade
- SQLite-safe local database by default, with PostgreSQL `DATABASE_URL` support
- SQLAlchemy entities and foreign-key relationships
- Persistent reproducible synthetic seed readings
- Deterministic environmental risk assessment
- Persistent alerts and ingestion logging
- Argon2 password hashing and secure signed session cookies
- CSV upload validation and local frontend/backend startup support
