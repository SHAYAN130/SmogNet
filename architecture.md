# SmogNet Architecture & Modular Design

SmogNet follows a modular, agent-based architecture to process, analyze, and visualize air quality data.

## 1. Modular Project Design

The project is decoupled into independent modules to ensure maintainability and scalability:

- **Data Layer (`data/`, `utils/`)**: Responsible for data ingestion from the Kaggle dataset, cleaning, and feature engineering.
- **Model Layer (`models/`)**: Encapsulates the Machine Learning logic. Contains Scikit-Learn pipelines for Anomaly Detection (e.g., Isolation Forest, Z-score baseline) and Source Classification.
- **Agentic Layer (`agents/`)**: The core workflow engine. 
  - *Monitoring Agent*: Polls new data and triggers anomaly detection.
  - *Analysis Agent*: Investigates anomalies, calling source classification models.
  - *Alert Agent*: Consumes analysis results to format and dispatch public alerts.
- **Presentation Layer (`dashboard/`)**: A Streamlit interface using Plotly to visualize pollutant trends, display anomaly points, and show recent alerts.

## 2. Multi-Agent Workflow

1. **Ingestion**: `utils.data_loader` reads the latest records from the Kaggle dataset.
2. **Monitoring**: The *Monitoring Agent* evaluates current pollutant levels against historical baselines using `models/anomaly_detector.py`.
3. **Analysis**: If an anomaly is flagged, the *Analysis Agent* runs `models/source_classifier.py` to deduce the likely cause (e.g., traffic, industrial, agricultural).
4. **Alerting**: The *Alert Agent* generates a natural language advisory based on severity.
5. **Visualization**: The *Streamlit Dashboard* continuously queries the backend outputs, refreshing Plotly charts and the alert feed.

## 3. Technology Stack
- **Language:** Python
- **Data Manipulation:** Pandas
- **Machine Learning:** Scikit-Learn
- **Visualization:** Plotly
- **Web App/Dashboard:** Streamlit
