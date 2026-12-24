"""
SmogNet Preprocessing Pipeline

This module provides a robust data preprocessing pipeline for the Pakistan Air Quality dataset.
Tasks performed:
1. Load CSV dataset
2. Remove duplicates
3. Convert datetime column
4. Sort by city and timestamp
5. Standardize city names
6. Handle missing values (interpolation + median fallback)
7. Remove negative pollutant values
8. Handle extreme outliers using IQR
9. Feature engineering (hour, month, weekday, season)
10. Save cleaned dataset
"""

import pandas as pd
import numpy as np
import logging
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler()]
)
logger = logging.getLogger('SmogNet-Preprocessor')

def load_dataset(file_path: str) -> pd.DataFrame:
    """Loads dataset from a CSV file."""
    logger.info(f"Loading dataset from {file_path}")
    try:
        df = pd.read_csv(file_path)
        logger.info(f"Loaded dataset with shape {df.shape}")
        return df
    except Exception as e:
        logger.error(f"Error loading dataset: {e}")
        raise

def remove_duplicates(df: pd.DataFrame) -> pd.DataFrame:
    """Removes duplicate rows from the dataset."""
    initial_len = len(df)
    df = df.drop_duplicates()
    logger.info(f"Removed {initial_len - len(df)} duplicate rows")
    return df

def convert_datetime(df: pd.DataFrame, date_col: str = 'Date') -> pd.DataFrame:
    """Converts the specified column to datetime objects."""
    # Dynamically find the date column if default is not present
    if date_col not in df.columns:
        possible_cols = ['date', 'timestamp', 'Datetime', 'datetime']
        for col in possible_cols:
            if col in df.columns:
                date_col = col
                break
    
    if date_col in df.columns:
        logger.info(f"Converting '{date_col}' to datetime")
        df[date_col] = pd.to_datetime(df[date_col], errors='coerce')
        df = df.dropna(subset=[date_col])  # Drop rows where parsing failed
    else:
        logger.warning("No datetime column found!")
        
    return df

def standardize_city_names(df: pd.DataFrame, city_col: str = 'City') -> pd.DataFrame:
    """Standardizes city names to Title Case and strips whitespace."""
    if city_col in df.columns:
        logger.info(f"Standardizing '{city_col}' column")
        df[city_col] = df[city_col].astype(str).str.strip().str.title()
    return df

def sort_by_city_and_time(df: pd.DataFrame, city_col: str = 'City', date_col: str = 'Date') -> pd.DataFrame:
    """Sorts values by city and timestamp sequentially."""
    date_col = next((col for col in ['Date', 'date', 'timestamp', 'Datetime', 'datetime'] if col in df.columns), date_col)
    
    if city_col in df.columns and date_col in df.columns:
        logger.info(f"Sorting by '{city_col}' and '{date_col}'")
        df = df.sort_values(by=[city_col, date_col]).reset_index(drop=True)
    elif date_col in df.columns:
        logger.info(f"Sorting by '{date_col}'")
        df = df.sort_values(by=[date_col]).reset_index(drop=True)
    return df

def handle_missing_values(df: pd.DataFrame, city_col: str = 'City') -> pd.DataFrame:
    """Handles missing values using linear interpolation and a median fallback."""
    logger.info("Handling missing values (interpolation + median fallback)")
    numeric_cols = df.select_dtypes(include=[np.number]).columns
    
    if city_col in df.columns:
        # Interpolate per city to maintain time-series consistency
        df[numeric_cols] = df.groupby(city_col)[numeric_cols].transform(
            lambda x: x.interpolate(method='linear', limit_direction='both')
        )
        # Median fallback per city for remaining nulls (e.g., at ends)
        df[numeric_cols] = df.groupby(city_col)[numeric_cols].transform(
            lambda x: x.fillna(x.median())
        )
    else:
        df[numeric_cols] = df[numeric_cols].interpolate(method='linear', limit_direction='both')
        
    # Global median fallback for any columns completely missing in a group
    df[numeric_cols] = df[numeric_cols].fillna(df[numeric_cols].median())
    return df

def remove_negative_pollutants(df: pd.DataFrame) -> pd.DataFrame:
    """Removes invalid negative values for numerical columns."""
    logger.info("Removing negative pollutant values")
    numeric_cols = df.select_dtypes(include=[np.number]).columns
    
    for col in numeric_cols:
        # Avoid zeroing out coordinate data if present
        if col not in ['Latitude', 'Longitude', 'lat', 'lon']:
            df.loc[df[col] < 0, col] = np.nan
            
    # Interpolate newly created NaNs
    df = handle_missing_values(df)
    return df

def handle_outliers_iqr(df: pd.DataFrame) -> pd.DataFrame:
    """Handles extreme outliers using the Interquartile Range (IQR) method."""
    logger.info("Handling outliers using IQR method")
    numeric_cols = df.select_dtypes(include=[np.number]).columns
    exclude = ['Latitude', 'Longitude', 'lat', 'lon', 'hour', 'month', 'weekday']
    cols_to_process = [c for c in numeric_cols if c not in exclude]
    
    for col in cols_to_process:
        Q1 = df[col].quantile(0.25)
        Q3 = df[col].quantile(0.75)
        IQR = Q3 - Q1
        lower_bound = Q1 - 1.5 * IQR
        upper_bound = Q3 + 1.5 * IQR
        
        # Cap instead of dropping to preserve time continuity
        df[col] = np.where(df[col] > upper_bound, upper_bound, df[col])
        df[col] = np.where(df[col] < lower_bound, max(0, lower_bound), df[col])
        
    return df

def get_season(month: int) -> str:
    """Maps a given month to its corresponding season in Pakistan."""
    if month in [12, 1, 2]:
        return 'Winter'
    elif month in [3, 4, 5]:
        return 'Spring'
    elif month in [6, 7, 8]:
        return 'Summer'
    else:
        return 'Autumn'

def create_temporal_features(df: pd.DataFrame, date_col: str = 'Date') -> pd.DataFrame:
    """Generates hour, month, weekday, and season features from datetime."""
    date_col = next((col for col in ['Date', 'date', 'timestamp', 'Datetime', 'datetime'] if col in df.columns), date_col)
    
    if date_col in df.columns:
        logger.info(f"Creating temporal features from '{date_col}'")
        df['hour'] = df[date_col].dt.hour
        df['month'] = df[date_col].dt.month
        df['weekday'] = df[date_col].dt.weekday
        df['season'] = df['month'].apply(get_season)
    return df

def save_dataset(df: pd.DataFrame, file_path: str) -> None:
    """Saves the cleaned Pandas DataFrame to a CSV file."""
    logger.info(f"Saving cleaned dataset to {file_path}")
    output_dir = Path(file_path).parent
    output_dir.mkdir(parents=True, exist_ok=True)
    df.to_csv(file_path, index=False)
    logger.info("Dataset saved successfully.")

def run_preprocessing_pipeline(input_path: str, output_path: str) -> pd.DataFrame:
    """Executes the end-to-end data preprocessing pipeline."""
    logger.info("=== Starting Preprocessing Pipeline ===")
    
    df = load_dataset(input_path)
    df = remove_duplicates(df)
    df = convert_datetime(df)
    df = standardize_city_names(df)
    df = sort_by_city_and_time(df)
    df = handle_missing_values(df)
    df = remove_negative_pollutants(df)
    df = handle_outliers_iqr(df)
    df = create_temporal_features(df)
    save_dataset(df, output_path)
    
    logger.info("=== Preprocessing Pipeline Completed ===")
    return df

if __name__ == '__main__':
    # ---------------------------------------------------------
    # EXECUTION INSTRUCTIONS:
    # 1. Ensure you have the raw CSV file from Kaggle.
    # 2. Place it in the 'data/' directory as 'raw_data.csv'.
    # 3. Run this script from the root 'SmogNet' directory:
    #       python utils/preprocess.py
    # 4. The output will be saved as 'data/cleaned_data.csv'.
    # ---------------------------------------------------------
    
    BASE_DIR = Path(__file__).parent.parent
    INPUT_FILE = BASE_DIR / 'data' / 'raw_data.csv'
    OUTPUT_FILE = BASE_DIR / 'data' / 'cleaned_data.csv'
    
    if INPUT_FILE.exists():
        run_preprocessing_pipeline(str(INPUT_FILE), str(OUTPUT_FILE))
    else:
        logger.warning(f"Input file not found at {INPUT_FILE}.")
        logger.warning("Please download the dataset and place it in the data/ folder as 'raw_data.csv'.")
