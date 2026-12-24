"""
SmogNet Monitoring Agent

This module implements the Monitoring Agent for the SmogNet multi-agent system.
It performs near real-time anomaly detection on multi-pollutant data using 
adaptive rolling Z-score statistical baselines, avoiding static thresholds.

Features:
- Rolling mean & standard deviation calculation
- Z-score anomaly detection: z = (x - μ) / σ
- City-specific and seasonal behavior support
- Multi-pollutant severity labeling
"""

import pandas as pd
import numpy as np
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler()]
)
logger = logging.getLogger('MonitoringAgent')

# Required pollutants
POLLUTANTS = ['PM2.5', 'PM10', 'NO', 'NO2', 'SO2', 'NH3', 'CO', 'O3']

class MonitoringAgent:
    """
    Monitoring Agent to detect abnormal pollution spikes adaptively.
    """
    def __init__(self, window_size: int = 24):
        """
        Initializes the Monitoring Agent.
        
        Args:
            window_size (int): The rolling window size for baseline calculation. 
                               Default is 24 (e.g., 24 hours).
        """
        self.window_size = window_size
        logger.info(f"Monitoring Agent initialized with rolling window = {self.window_size}")

    def assign_severity(self, z_score: float) -> str:
        """
        Assigns severity labels based on the calculated Z-score.
        
        Args:
            z_score (float): The calculated Z-score for a data point.
            
        Returns:
            str: Severity label (Normal, Warning, Critical, Hazardous)
        """
        if pd.isna(z_score):
            return 'Unknown'
        
        # Adaptive severity thresholds based on statistical variance
        if z_score < 2.0:
            return 'Normal'
        elif z_score < 3.0:
            return 'Warning (Moderate Spike)'
        elif z_score < 4.0:
            return 'Critical (High Spike)'
        else:
            return 'Hazardous (Extreme Anomaly)'

    def detect_anomalies(self, df: pd.DataFrame, city_col: str = 'City', season_col: str = 'season') -> pd.DataFrame:
        """
        Calculates rolling statistics and Z-scores to detect anomalies.
        Supports city-specific and seasonal behaviors by grouping data appropriately.
        
        Formula: z = (x - μ) / σ
        
        Args:
            df (pd.DataFrame): The input dataframe containing pollutant data.
            city_col (str): Column name for City.
            season_col (str): Column name for Season.
            
        Returns:
            pd.DataFrame: DataFrame with appended rolling stats, z-scores, and severities.
        """
        logger.info("Starting adaptive anomaly detection...")
        df_result = df.copy()
        
        # Filter available pollutants from the required list
        available_pollutants = [p for p in POLLUTANTS if p in df_result.columns]
        
        if not available_pollutants:
            logger.warning("No target pollutants found in the dataset.")
            return df_result
            
        # Determine grouping columns for localized/seasonal baselines
        group_cols = []
        if city_col in df_result.columns:
            group_cols.append(city_col)
            logger.info("City-specific behavior enabled.")
        if season_col in df_result.columns:
            group_cols.append(season_col)
            logger.info("Seasonal behavior enabled.")

        epsilon = 1e-8  # Small constant to prevent division by zero
        
        for col in available_pollutants:
            logger.info(f"Calculating rolling Z-scores for: {col}")
            
            if group_cols:
                # Grouped rolling statistics
                rolling_group = df_result.groupby(group_cols)[col].rolling(window=self.window_size, min_periods=1)
                rolling_mean = rolling_group.mean().reset_index(level=group_cols, drop=True)
                rolling_std = rolling_group.std().reset_index(level=group_cols, drop=True)
            else:
                # Global rolling statistics if no groups exist
                rolling_mean = df_result[col].rolling(window=self.window_size, min_periods=1).mean()
                rolling_std = df_result[col].rolling(window=self.window_size, min_periods=1).std()
            
            # Align indices back to original dataframe
            rolling_mean = rolling_mean.reindex(df_result.index)
            rolling_std = rolling_std.reindex(df_result.index)
            
            # Save baselines (optional, but good for transparency/dashboard)
            df_result[f'{col}_rolling_mean'] = rolling_mean
            df_result[f'{col}_rolling_std'] = rolling_std
            
            # Calculate Z-score: z = (x - μ) / σ
            z_col = f'{col}_zscore'
            df_result[z_col] = (df_result[col] - rolling_mean) / (rolling_std + epsilon)
            
            # Generate severity labels based on z-score
            sev_col = f'{col}_severity'
            df_result[sev_col] = df_result[z_col].apply(self.assign_severity)
            
        logger.info("Anomaly detection completed successfully.")
        return df_result


def run_simulation():
    """
    Executes a simulation with mock data to demonstrate the Monitoring Agent.
    """
    logger.info("=== Starting Monitoring Agent Simulation ===")
    
    # 1. Generate synthetic hourly data for two cities
    np.random.seed(42)
    dates = pd.date_range(start='2023-01-01', periods=100, freq='h')
    
    df_sim = pd.DataFrame({
        'Date': dates,
        'City': ['Lahore'] * 50 + ['Karachi'] * 50,
        'season': ['Winter'] * 100,
        'PM2.5': np.random.normal(loc=55.0, scale=8.0, size=100),
        'NO2': np.random.normal(loc=25.0, scale=4.0, size=100)
    })
    
    # 2. Inject deliberate anomalies (spikes)
    # Spike in Lahore (Critical)
    df_sim.loc[45, 'PM2.5'] = 140.0 
    # Spike in Karachi (Hazardous)
    df_sim.loc[95, 'NO2'] = 110.0   
    
    logger.info("Synthetic data with injected anomalies generated.")
    
    # 3. Initialize Agent and process data
    agent = MonitoringAgent(window_size=12) # 12-hour rolling window for simulation
    df_analyzed = agent.detect_anomalies(df_sim)
    
    # 4. Extract and display anomalous events
    anomalies = df_analyzed[
        (df_analyzed['PM2.5_severity'] != 'Normal') | 
        (df_analyzed['NO2_severity'] != 'Normal')
    ]
    
    print("\n" + "="*50)
    print("🚨 SIMULATION RESULTS: DETECTED ANOMALIES 🚨")
    print("="*50)
    
    for _, row in anomalies.iterrows():
        print(f"Time: {row['Date']}")
        print(f"City: {row['City']} | Season: {row['season']}")
        
        if row['PM2.5_severity'] != 'Normal':
            print(f"  -> PM2.5 Spike: {row['PM2.5']:.2f} (Z-Score: {row['PM2.5_zscore']:.2f})")
            print(f"  -> Severity:    {row['PM2.5_severity']}")
            
        if row['NO2_severity'] != 'Normal':
            print(f"  -> NO2 Spike:   {row['NO2']:.2f} (Z-Score: {row['NO2_zscore']:.2f})")
            print(f"  -> Severity:    {row['NO2_severity']}")
        print("-" * 50)


if __name__ == '__main__':
    run_simulation()
