import streamlit as st
import pandas as pd
import dashboard.visualizations as vis

def render_kpi(label, value, delta=None):
    st.metric(label, value, delta=delta)

def page_live_monitoring(df, selected_city):
    st.header("🏠 Live Monitoring Dashboard")
    city_df = df[df['City'] == selected_city] if selected_city != "All" else df
    
    if city_df.empty:
        st.warning("No data found for the current selection.")
        return
        
    latest = city_df.iloc[-1]
    
    st.markdown("### Current Regional Status")
    c1, c2, c3, c4 = st.columns(4)
    with c1: render_kpi("PM2.5 (µg/m³)", f"{latest.get('PM2.5', 0):.1f}")
    with c2: render_kpi("PM10 (µg/m³)", f"{latest.get('PM10', 0):.1f}")
    with c3: render_kpi("NO2 (µg/m³)", f"{latest.get('NO2', 0):.1f}")
    
    # Severity Badge
    source = latest.get('predicted_source', 'Normal')
    color = "#00cc66" if source == 'Normal' else "#ff3300"
    with c4:
        st.markdown(f"**Primary Source:**")
        st.markdown(f'<div style="background-color:{color}; padding:10px; border-radius:5px; text-align:center; font-weight:bold;">{source}</div>', unsafe_allow_html=True)
    
    st.markdown("---")
    st.plotly_chart(vis.plot_trend_chart(city_df, 'PM2.5'), use_container_width=True)
    
    st.subheader("🔴 Live Anomaly Ticker")
    anomalies = city_df[city_df.get('predicted_source', 'Normal') != 'Normal'].tail(3)
    if anomalies.empty:
        st.success("Air quality is within normal parameters.")
    else:
        for _, row in anomalies.iterrows():
            st.error(f"**{row['Date']} ({row['City']}):** {row.get('public_alert', 'Anomaly detected.')}")


def page_city_intelligence(df):
    st.header("🌍 City Intelligence Explorer")
    st.markdown("Analyze comparative pollution density across major regions.")
    
    st.plotly_chart(vis.plot_pollution_heatmap(df, ['PM2.5', 'PM10', 'NO2', 'CO', 'SO2', 'NH3']), use_container_width=True)
    
    st.subheader("Region Leaderboard (Cleanest to Most Polluted)")
    avg = df.groupby('City')['PM2.5'].mean().sort_values().reset_index()
    avg = avg.rename(columns={'PM2.5': 'Average PM2.5 (µg/m³)'})
    st.dataframe(avg, use_container_width=True)


def page_analytics(df):
    st.header("📊 Pollution Analytics & Trends")
    c1, c2 = st.columns(2)
    with c1: 
        st.plotly_chart(vis.plot_correlation_heatmap(df, ['PM2.5', 'PM10', 'NO2', 'CO', 'SO2', 'NH3']), use_container_width=True)
    with c2: 
        st.plotly_chart(vis.plot_anomaly_frequency(df), use_container_width=True)


def page_story_mode(df):
    st.header("🧠 AI Story Mode")
    st.markdown("Translating complex environmental data into a readable narrative feed.")
    st.markdown("---")
    
    anomalies = df[df.get('predicted_source', 'Normal') != 'Normal'].sort_values('Date', ascending=False).head(20)
    
    if anomalies.empty:
        st.info("No significant events to report. The environment has remained stable.")
        return
        
    for _, row in anomalies.iterrows():
        time_str = pd.to_datetime(row['Date']).strftime('%I:%M %p, %b %d')
        st.markdown(f"""
        <div style="background-color:rgba(255,255,255,0.05); padding:15px; border-radius:8px; margin-bottom:10px; border-left:4px solid #4da6ff;">
            <strong>{time_str}</strong> — In <strong>{row['City']}</strong>, {row.get('source_reasoning', '').lower()}, resulting in a sudden <strong>{row['predicted_source']}</strong> event.
        </div>
        """, unsafe_allow_html=True)


def page_explainability(df):
    st.header("⚠️ Explainability Panel")
    st.markdown("Understand exactly *why* the AI flagged specific events.")
    
    anomalies = df[df.get('predicted_source', 'Normal') != 'Normal'].tail(15)
    
    if anomalies.empty:
        st.success("No active alerts require explanation.")
        return
        
    for _, row in anomalies.iterrows():
        title = f"🔍 {row['predicted_source']} detected in {row['City']} at {row['Date']}"
        with st.expander(title):
            st.markdown(f"**Mathematical Trigger:** {row.get('source_reasoning', 'Threshold Exceeded')}")
            st.markdown(f"**AI Confidence Score:** `{row.get('source_confidence', 0)}%`")
            st.markdown(f"**Generated Public Alert:**")
            st.info(row.get('public_alert', 'N/A'))


def page_health_risk(df, selected_city):
    st.header("😷 Health Risk Dashboard")
    city_df = df[df['City'] == selected_city] if selected_city != "All" else df
    latest = city_df.iloc[-1] if not city_df.empty else None
    
    if latest is not None:
        score = latest.get('population_risk_score', 0)
        
        c1, c2 = st.columns([1, 1.5])
        with c1:
            st.plotly_chart(vis.plot_gauge_chart(score), use_container_width=True)
            
        with c2:
            st.markdown("### Vulnerable Demographics")
            if score < 3:
                st.success("🟢 Safe for everyone.")
            elif score < 7:
                st.warning("🟡 👶 Children & 👴 Elderly should limit outdoor exertion.")
            else:
                st.error("🔴 🫁 Asthma patients and general public should stay indoors.")
            
            st.markdown("### AI Safety Recommendations")
            alert_text = latest.get('public_alert', 'Air quality is normal. Enjoy the outdoors.')
            st.info(alert_text)


def page_agent_view(payload):
    st.header("🤖 Agent System View")
    st.markdown("Live view of the SmogNet AI System Brain architecture.")
    st.markdown("---")
    
    c1, c2 = st.columns(2)
    def render_agent_card(name, status, desc, extra=""):
        color = "#00ff00" if status == 'Active' else "#888"
        st.markdown(f"""
        <div style="background-color:rgba(255,255,255,0.05); padding:20px; border-radius:10px; margin-bottom:15px; border-left:4px solid {color}; box-shadow: 0 4px 6px rgba(0,0,0,0.3);">
            <h4 style="margin:0;">{name}</h4>
            <span style="color:{color}; font-size:12px; font-weight:bold;">● {status.upper()}</span>
            <p style="margin-top:10px; color:#ccc; font-size:14px;">{desc}</p>
            {f'<p style="color:#aaa; font-size:12px; margin:0;"><em>{extra}</em></p>' if extra else ''}
        </div>
        """, unsafe_allow_html=True)
        
    with c1:
        render_agent_card(
            "Monitoring Agent", "Active", 
            "Continuously calculating rolling baseline Z-scores across all multi-pollutant arrays."
        )
        render_agent_card(
            "Classification Agent", "Active", 
            "Heuristic inference engine standing by for anomaly triggers.",
            f"Detected {payload.get('anomalies_detected', 0)} distinct signatures."
        )
    with c2:
        render_agent_card(
            "Risk Assessment Agent", "Active", 
            "Vulnerability demographic mapping initialized."
        )
        render_agent_card(
            "Alert Generation Agent", "Active", 
            "Translating mathematical thresholds into NLP advisory paragraphs.",
            f"Generated {payload.get('anomalies_detected', 0)} public health alerts."
        )
