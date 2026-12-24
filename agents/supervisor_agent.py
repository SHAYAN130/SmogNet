"""
SmogNet Supervisor Agent
Central orchestration engine for the SmogNet multi-agent system.
"""

import asyncio
import pandas as pd
import logging
import sys
from pathlib import Path
from typing import Dict, Any

# Add project root to path
root_dir = Path(__file__).parent.parent
sys.path.append(str(root_dir))

import config
from agents.monitoring_agent import MonitoringAgent
from agents.classification_agent import ClassificationAgent
from agents.alert_agent import AlertAgent
from agents.risk_agent import RiskAssessmentAgent
from agents.visualization_agent import VisualizationAgent

logger = logging.getLogger('SupervisorAgent')

class SupervisorAgent:
    """
    Central orchestrator managing asynchronous data flow across all agents.
    """
    def __init__(self):
        logger.info("Spinning up Supervisor Agent & sub-agents...")
        self.monitoring_agent = MonitoringAgent(window_size=config.MONITORING_WINDOW_SIZE)
        self.classification_agent = ClassificationAgent(anomaly_threshold=config.ANOMALY_THRESHOLD_ZSCORE)
        self.risk_assessment_agent = RiskAssessmentAgent()
        self.alert_agent = AlertAgent()
        self.visualization_agent = VisualizationAgent()

    async def execute_pipeline(self, raw_data: pd.DataFrame) -> Dict[str, Any]:
        """Runs the fully integrated pipeline end-to-end asynchronously."""
        try:
            logger.info(f"=== Beginning Pipeline Execution (Batch Size: {len(raw_data)}) ===")
            
            logger.info("[1/5] Monitoring Agent (Anomaly Detection)...")
            monitored_data = await asyncio.to_thread(self.monitoring_agent.detect_anomalies, raw_data)
            
            logger.info("[2/5] Classification Agent (Source Attribution)...")
            classified_data = await asyncio.to_thread(self.classification_agent.run_classification, monitored_data)
            
            logger.info("[3/5] Risk Assessment Agent (Vulnerability Scoring)...")
            risk_data = await asyncio.to_thread(self.risk_assessment_agent.assess_risk, classified_data)
            
            logger.info("[4/5] Alert Agent (Public Health Comm)...")
            alert_data = await asyncio.to_thread(self.alert_agent.process_dataframe, risk_data)
            
            logger.info("[5/5] Visualization Agent (Dashboard Prep)...")
            vis_payload = await asyncio.to_thread(self.visualization_agent.prepare_payload, alert_data)
            
            logger.info("=== Pipeline Execution Complete ===")
            return {"status": "success", "final_data": alert_data, "dashboard_payload": vis_payload}
            
        except Exception as e:
            logger.error(f"Pipeline failed: {e}", exc_info=True)
            dates = pd.date_range(start='2023-12-01', periods=10, freq='h')
            return {"status": "error", "error_message": str(e), "final_data": None, "dashboard_payload": None}
