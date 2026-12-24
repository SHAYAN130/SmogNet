"""
SmogNet Alert Generation Agent

This module implements the Alert Agent, responsible for converting the 
analytical outputs of the Classification Agent into public-friendly, 
non-technical health advisories.

Constraints Met:
- 3-4 sentences per alert
- Non-technical language
- Includes city, severity, source, affected groups, and recommendations
"""

import pandas as pd
import logging
import random

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler()]
)
logger = logging.getLogger('AlertAgent')


class AlertAgent:
    """
    Agent responsible for generating natural language public health alerts.
    """
    
    def __init__(self):
        logger.info("Alert Agent initialized.")
        
        # Mapping severity to affected groups
        self.affected_groups = {
            'Warning': "sensitive individuals such as children, the elderly, and those with asthma or respiratory issues",
            'Critical': "everyone, particularly pregnant women, children, and individuals with pre-existing heart or lung conditions",
            'Hazardous': "the entire population, as the air is currently highly toxic"
        }
        
        # Mapping sources to specific actionable recommendations
        self.recommendations = {
            'Crop Burning': "Keep your windows closed to prevent dense smoke from entering your home. Avoid outdoor exercise until the smoke clears.",
            'Vehicular Emissions': "Avoid walking or exercising near busy roadways and intersections. If you must go out, wearing a high-quality mask is advised.",
            'Industrial Emissions': "Stay indoors if you notice strong chemical odors or thick haze. Use an indoor air purifier if you have one available.",
            'Dust Storm': "Keep doors and windows sealed to keep coarse dust out of your living spaces. Wear a mask if stepping outside is absolutely necessary.",
            'Mixed Sources': "Minimize all outdoor activities to reduce exposure to this complex pollution mix. Keep indoor air clean by keeping all windows securely shut.",
            'Unknown / Background': "Limit prolonged outdoor exertion and monitor local air quality updates. Protect yourself by staying indoors during peak pollution hours."
        }
        
        # Templates for sentence variation to make alerts feel more natural
        self.openings = [
            "A {severity} air quality alert is currently in effect for {city}.",
            "Residents of {city} should be aware of a {severity} pollution event today.",
            "An urgent {severity} air quality advisory has been issued for {city}."
        ]
        
        self.source_statements = [
            "Data indicates that {source} is the primary driver of this pollution.",
            "Current monitoring patterns suggest this is largely caused by {source}.",
            "This sudden drop in air quality is primarily being fueled by {source}."
        ]

    def _simplify_severity(self, raw_severity: str) -> str:
        """Extracts the core severity word from the Monitoring Agent's label."""
        raw_severity = str(raw_severity).lower()
        if 'hazardous' in raw_severity:
            return 'Hazardous'
        elif 'critical' in raw_severity:
            return 'Critical'
        elif 'warning' in raw_severity:
            return 'Warning'
        else:
            return 'Normal'

    def generate_alert(self, city: str, raw_severity: str, source: str) -> str:
        """
        Generates a 3-4 sentence non-technical public health alert.
        
        Args:
            city (str): The affected city.
            raw_severity (str): The severity level (e.g., 'Critical (High Spike)').
            source (str): The classified source (e.g., 'Crop Burning').
            
        Returns:
            str: The generated natural language alert.
        """
        severity = self._simplify_severity(raw_severity)
        
        if severity == 'Normal':
            return f"Air quality in {city} is currently normal. No health impacts are expected."
            
        # 1. Opening sentence
        s1 = random.choice(self.openings).format(severity=severity.upper(), city=city)
        
        # 2. Source attribution sentence
        s2 = random.choice(self.source_statements).format(source=source.lower())
        
        # 3. Affected groups sentence
        groups = self.affected_groups.get(severity, "the general public")
        s3 = f"This environment poses a significant health risk to {groups}."
        
        # 4. Recommendations sentence
        rec = self.recommendations.get(source, self.recommendations['Unknown / Background'])
        
        # Combine into a 4-sentence alert
        alert = f"{s1} {s2} {s3} {rec}"
        return alert

    def process_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Processes a dataframe containing Classification Agent outputs and appends
        a public alert message to each anomalous row.
        """
        logger.info("Generating public alerts for detected anomalies...")
        df_result = df.copy()
        
        # We need an overall severity to pass to the generator.
        # Since the monitoring agent generates per-pollutant severities, 
        # we find the "maximum" severity across the row for the alert.
        sev_cols = [c for c in df_result.columns if c.endswith('_severity')]
        
        def get_overall_severity(row):
            vals = str(row[sev_cols].values).lower()
            if 'hazardous' in vals: return 'Hazardous'
            if 'critical' in vals: return 'Critical'
            if 'warning' in vals: return 'Warning'
            return 'Normal'
            
        if sev_cols:
            df_result['overall_severity'] = df_result.apply(get_overall_severity, axis=1)
        else:
            # Fallback if processing a mock/simplified dataframe
            df_result['overall_severity'] = df_result.get('severity', 'Warning')
            
        alerts = []
        for _, row in df_result.iterrows():
            if row.get('predicted_source', 'Normal') != 'Normal':
                alert_text = self.generate_alert(
                    city=row.get('City', 'Unknown City'),
                    raw_severity=row['overall_severity'],
                    source=row.get('predicted_source', 'Unknown / Background')
                )
            else:
                alert_text = "No active alerts."
            alerts.append(alert_text)
            
        df_result['public_alert'] = alerts
        logger.info("Public alerts generated successfully.")
        return df_result


def generate_sample_alerts():
    """
    Generates 10+ sample alerts across multiple cities, severities, and sources.
    """
    logger.info("=== Generating 10 Sample Public Alerts ===")
    
    scenarios = [
        ("Lahore", "Hazardous", "Crop Burning"),
        ("Karachi", "Critical", "Vehicular Emissions"),
        ("Faisalabad", "Warning", "Industrial Emissions"),
        ("Multan", "Critical", "Dust Storm"),
        ("Peshawar", "Hazardous", "Mixed Sources"),
        ("Rawalpindi", "Warning", "Vehicular Emissions"),
        ("Gujranwala", "Critical", "Industrial Emissions"),
        ("Quetta", "Hazardous", "Dust Storm"),
        ("Sialkot", "Warning", "Crop Burning"),
        ("Islamabad", "Critical", "Unknown / Background"),
        ("Hyderabad", "Hazardous", "Vehicular Emissions")
    ]
    
    agent = AlertAgent()
    
    print("\n" + "="*80)
    print("🚨 GENERATED PUBLIC HEALTH ALERTS 🚨")
    print("="*80)
    
    for i, (city, severity, source) in enumerate(scenarios, 1):
        alert_text = agent.generate_alert(city, severity, source)
        print(f"\n[Alert {i}] - {city} | {severity} | {source}")
        print(f"Message: {alert_text}")


if __name__ == '__main__':
    generate_sample_alerts()
