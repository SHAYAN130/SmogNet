from __future__ import annotations

from datetime import datetime, timedelta
from random import Random
from typing import Any


class SmogNetService:
    """Generate realistic synthetic air-quality data for the project dashboard."""

    def __init__(self) -> None:
        self.random = Random(42)
        self.cities = [
            "Lahore",
            "Karachi",
            "Islamabad",
            "Faisalabad",
            "Multan",
            "Peshawar",
        ]
        self.city_profiles = {
            "Lahore": {"base_pm25": 88, "base_pm10": 126, "source": "Crop Burning"},
            "Karachi": {"base_pm25": 62, "base_pm10": 94, "source": "Vehicular Emissions"},
            "Islamabad": {"base_pm25": 44, "base_pm10": 68, "source": "Urban Background"},
            "Faisalabad": {"base_pm25": 72, "base_pm10": 110, "source": "Industrial Emissions"},
            "Multan": {"base_pm25": 68, "base_pm10": 102, "source": "Dust Storm"},
            "Peshawar": {"base_pm25": 54, "base_pm10": 86, "source": "Mixed Sources"},
        }

    def _clamp(self, value: float, minimum: float, maximum: float) -> float:
        return max(minimum, min(maximum, value))

    def _build_snapshot(self, city: str, hours_ago: int) -> dict[str, Any]:
        profile = self.city_profiles[city]
        drift = (hours_ago % 12) * 1.8
        pm25 = profile["base_pm25"] + self.random.uniform(-14, 18) - drift
        pm10 = profile["base_pm10"] + self.random.uniform(-20, 26) - (drift * 1.25)
        no2 = max(10, 28 + self.random.uniform(-8, 14) - (hours_ago * 0.3))
        so2 = max(4, 18 + self.random.uniform(-8, 10) - (hours_ago * 0.2))

        pm25 = round(self._clamp(pm25, 16, 150), 1)
        pm10 = round(self._clamp(pm10, 24, 185), 1)
        no2 = round(self._clamp(no2, 8, 80), 1)
        so2 = round(self._clamp(so2, 3, 70), 1)

        aqi = round(self._clamp((pm25 * 1.1) + (pm10 * 0.35) + (no2 * 0.8) + (so2 * 0.5), 20, 180), 1)

        if aqi >= 120:
            severity = "Hazardous"
        elif aqi >= 90:
            severity = "Critical"
        elif aqi >= 55:
            severity = "Warning"
        else:
            severity = "Normal"

        source = profile["source"] if severity != "Normal" else "Normal"

        return {
            "city": city,
            "timestamp": (datetime.now() - timedelta(hours=hours_ago)).strftime("%Y-%m-%d %H:%M"),
            "pm25": pm25,
            "pm10": pm10,
            "no2": no2,
            "so2": so2,
            "aqi": int(aqi),
            "severity": severity,
            "source": source,
            "status": "alert" if severity != "Normal" else "stable",
            "trend": "up" if hours_ago % 2 == 0 else "down",
        }

    def get_summary(self) -> dict[str, Any]:
        city_snapshots = [self._build_snapshot(city, index) for index, city in enumerate(self.cities)]
        active_alerts = [city for city in city_snapshots if city["severity"] != "Normal"]
        avg_aqi = round(sum(city["aqi"] for city in city_snapshots) / len(city_snapshots), 1)

        return {
            "cities": len(self.cities),
            "alerts": len(active_alerts),
            "avg_aqi": avg_aqi,
            "status": "active" if active_alerts else "stable",
            "cities_data": city_snapshots,
            "severity_breakdown": {
                "normal": sum(city["severity"] == "Normal" for city in city_snapshots),
                "warning": sum(city["severity"] == "Warning" for city in city_snapshots),
                "critical": sum(city["severity"] == "Critical" for city in city_snapshots),
                "hazardous": sum(city["severity"] == "Hazardous" for city in city_snapshots),
            },
        }

    def get_alerts(self) -> list[dict[str, Any]]:
        summaries = self.get_summary()["cities_data"]
        alerts = []
        for city in summaries:
            if city["severity"] == "Normal":
                continue
            alerts.append(
                {
                    "city": city["city"],
                    "severity": city["severity"],
                    "source": city["source"],
                    "message": f"{city['city']} is experiencing {city['severity'].lower()} air quality due to {city['source']}.",
                    "timestamp": city["timestamp"],
                }
            )
        return alerts

    def get_timeline(self) -> list[dict[str, Any]]:
        points: list[dict[str, Any]] = []
        for city in self.cities:
            for hours_ago in range(24):
                snapshot = self._build_snapshot(city, hours_ago)
                points.append(snapshot)
        return points

    def get_dashboard_data(self) -> dict[str, Any]:
        summary = self.get_summary()
        return {
            "summary": summary,
            "alerts": self.get_alerts(),
            "timeline": self.get_timeline(),
        }
