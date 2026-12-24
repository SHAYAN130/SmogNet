import pandas as pd
import logging
from typing import Dict, Any

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler()]
)
logger = logging.getLogger('VisualizationAgent')

class VisualizationAgent:
    """
    Agent responsible for transforming intelligence outputs into JSON-serializable
    payloads for frontend rendering (Streamlit Dashboard).
    """
    def __init__(self):
        logger.info("Visualization Agent initialized.")
        
    def prepare_payload(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Prepares dashboard metrics and filters.
        """
        logger.info("Formatting intelligence payload for Dashboard...")
        
        anomalies = df[df.get('predicted_source', 'Normal') != 'Normal']
        alerts = anomalies['public_alert'].tolist() if 'public_alert' in anomalies.columns else []
        
        payload = {
            "total_records_processed": len(df),
            "anomalies_detected": len(anomalies),
            "anomaly_rate": round(len(anomalies) / len(df) * 100, 2) if len(df) > 0 else 0.0,
            "latest_alerts": alerts[-5:] if alerts else [], # Top 5 latest alerts
            "status": "ready_for_render"
        }
        
        logger.info("Payload preparation complete.")
        return payload
