"""
SmogNet Central Configuration
"""
from pathlib import Path

# Base Paths
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / 'data'
RAW_DATA_PATH = DATA_DIR / 'raw_data.csv'
CLEAN_DATA_PATH = DATA_DIR / 'cleaned_data.csv'

# Target Pollutants
POLLUTANTS = ['PM2.5', 'PM10', 'NO', 'NO2', 'SO2', 'NH3', 'CO', 'O3']

# Agent Hyperparameters
MONITORING_WINDOW_SIZE = 24  # 24-hour rolling window for baselines
ANOMALY_THRESHOLD_ZSCORE = 2.0  # Z-score threshold to flag an anomaly
