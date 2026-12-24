"""
SmogNet Environmental Intelligence Dashboard (HCI Redesign)
"""
import streamlit as st
import pandas as pd
import numpy as np
import asyncio
import sys
from pathlib import Path

# Add project root to path
root_dir = Path(__file__).parent.parent
sys.path.append(str(root_dir))

import config
from agents.supervisor_agent import SupervisorAgent
from utils.preprocess import run_preprocessing_pipeline
from dashboard.pages import (
    page_live_monitoring, page_city_intelligence, page_analytics,
    page_story_mode, page_explainability, page_health_risk, page_agent_view
)

# ---------------------------------------------------------
# App Configuration & Styling
# ---------------------------------------------------------
st.set_page_config(page_title="SmogNet AI", page_icon="🌍", layout="wide", initial_sidebar_state="expanded")

st.markdown("""
<style>
    /* Premium Dark Theme */
    .stApp { background: linear-gradient(to bottom right, #0e1117, #151923); }
    /* Hide default header padding */
    .block-container { padding-top: 2rem !important; }
    /* Card stylings */
    div[data-testid="stMetricValue"] { font-size: 2rem; }
    div[data-testid="stSidebar"] { background-color: #11141a; }
</style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------
# Data Loading & Global State
# ---------------------------------------------------------
@st.cache_data(show_spinner=False)
def load_and_process_data():
    if config.RAW_DATA_PATH.exists():
        df = run_preprocessing_pipeline(str(config.RAW_DATA_PATH), str(config.CLEAN_DATA_PATH))
    else:
        # Fallback simulation generator
        dates = pd.date_range(start='2023-01-01', periods=300, freq='h')
        cities = ['Lahore', 'Karachi', 'Islamabad', 'Faisalabad']
        rows = []
        for city in cities:
            for i, date in enumerate(dates):
                season = 'Winter' if date.month in [12,1,2] else ('Summer' if date.month in [6,7,8] else 'Spring')
                pm25, pm10, no2, co, nh3, so2 = np.random.normal(40,10), np.random.normal(50,15), np.random.normal(20,5), np.random.normal(2,0.5), np.random.normal(5,1), np.random.normal(3,1)
                
                # Injected anomalies
                if city == 'Lahore' and i % 50 == 0: nh3+=40; co+=10 # Crop Burning
                if city == 'Karachi' and i % 70 == 0: pm10+=150 # Dust Storm
                if city == 'Faisalabad' and i % 90 == 0: so2+=30 # Industrial
                
                rows.append({'Date': date, 'City': city, 'season': season, 'PM2.5': pm25, 'PM10': pm10, 'NO2': no2, 'CO': co, 'NH3': nh3, 'SO2': so2})
        df = pd.DataFrame(rows)

    supervisor = SupervisorAgent()
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    return loop.run_until_complete(supervisor.execute_pipeline(df))

if 'sys_data' not in st.session_state:
    with st.spinner("Initializing Agentic AI System and generating environmental intelligence..."):
        st.session_state.sys_data = load_and_process_data()

result = st.session_state.sys_data
if result['status'] == 'error':
    st.error(f"Critical System Failure: {result['error_message']}")
    st.stop()

# ---------------------------------------------------------
# Global Topbar UI
# ---------------------------------------------------------
t1, t2, t3, t4 = st.columns([3, 1, 1.5, 2.5])
t1.markdown("## 🌍 SmogNet AI")
t2.markdown("<div style='margin-top:20px; color:#00ff00; font-weight:bold;'>● LIVE</div>", unsafe_allow_html=True)
t3.markdown(f"<div style='margin-top:20px; color:#ccc;'>🕒 {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M')}</div>", unsafe_allow_html=True)
search_query = t4.text_input("🔍 Global Search (City, Pollutant, Keyword)...", placeholder="e.g. Lahore, Crop Burning")

df = result['final_data'].copy()

# Apply Global Search filter across multiple columns
if search_query:
    q = search_query.lower()
    df = df[
        df['City'].str.lower().str.contains(q) | 
        df['predicted_source'].str.lower().str.contains(q) |
        (df['public_alert'].str.lower().str.contains(q) if 'public_alert' in df.columns else False)
    ]

# ---------------------------------------------------------
# Sidebar Navigation & Filters
# ---------------------------------------------------------
st.sidebar.markdown("### 📌 Navigation")
selected_page = st.sidebar.radio("Pages", [
    "🏠 Live Monitoring Dashboard", 
    "🌍 City Intelligence Explorer", 
    "📊 Pollution Analytics", 
    "🧠 AI Story Mode", 
    "⚠️ Explainability Panel", 
    "😷 Health Risk Dashboard", 
    "🤖 Agent System View"
], label_visibility="collapsed")

st.sidebar.markdown("---")
st.sidebar.markdown("### 🎛️ Global Filters")
all_cities = ["All"] + df['City'].unique().tolist()
selected_city = st.sidebar.selectbox("Filter by Region", all_cities)
sim_toggle = st.sidebar.toggle("Live Simulation Sync", value=True)

# ---------------------------------------------------------
# Page Router
# ---------------------------------------------------------
st.markdown("---") # Divider between topbar and content

if selected_page == "🏠 Live Monitoring Dashboard":
    page_live_monitoring(df, selected_city)
elif selected_page == "🌍 City Intelligence Explorer":
    page_city_intelligence(df)
elif selected_page == "📊 Pollution Analytics":
    page_analytics(df)
elif selected_page == "🧠 AI Story Mode":
    page_story_mode(df)
elif selected_page == "⚠️ Explainability Panel":
    page_explainability(df)
elif selected_page == "😷 Health Risk Dashboard":
    page_health_risk(df, selected_city)
elif selected_page == "🤖 Agent System View":
    page_agent_view(result['dashboard_payload'])
