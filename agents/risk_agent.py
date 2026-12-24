import pandas as pd
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler()]
)
logger = logging.getLogger('RiskAssessmentAgent')

class RiskAssessmentAgent:
    """
    Agent responsible for assessing population vulnerability and quantifying 
    the health risk posed by a detected anomaly.
    """
    def __init__(self):
        logger.info("Risk Assessment Agent initialized.")
        
    def assess_risk(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Evaluates risk based on source severity and pollutant combinations.
        Returns a Risk Score out of 10.0.
        """
        logger.info("Evaluating population vulnerability and calculating risk scores...")
        df_result = df.copy()
        
        def _pm25_subindex(value: float) -> float:
            if pd.isna(value):
                return 0.0
            if value <= 12:
                return value * 4.16
            if value <= 35.4:
                return 50 + (value - 12) * (50 / 23.4)
            if value <= 55.4:
                return 100 + (value - 35.4) * (50 / 20)
            if value <= 150.4:
                return 150 + (value - 55.4) * (100 / 95)
            if value <= 250.4:
                return 200 + (value - 150.4) * (100 / 100)
            return 300 + min(value - 250.4, 249.6)

        pm25 = df_result['PM2.5'] if 'PM2.5' in df_result else 0
        pm10 = df_result['PM10'] if 'PM10' in df_result else 0
        no2 = df_result['NO2'] if 'NO2' in df_result else 0
        df_result['environmental_aqi'] = df_result.apply(
            lambda row: round(max(
                _pm25_subindex(row.get('PM2.5', 0) or 0),
                min(300, (row.get('PM10', 0) or 0) * 0.9),
                min(300, (row.get('NO2', 0) or 0) * 2.5),
            ), 1),
            axis=1,
        )
        df_result['population_risk_score'] = (df_result['environmental_aqi'] / 10).clip(0, 10).round(2)
            
        logger.info("Risk Assessment completed.")
        return df_result
