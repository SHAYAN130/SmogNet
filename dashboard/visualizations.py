import plotly.express as px
import plotly.graph_objects as go
import pandas as pd

def style_fig(fig):
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=10, r=10, t=40, b=10),
        hovermode="x unified",
        title_x=0.5
    )
    return fig

def plot_trend_chart(df, pollutant):
    fig = px.line(
        df, x='Date', y=pollutant, color='City', 
        title=f"Live {pollutant} Trends",
        color_discrete_sequence=px.colors.qualitative.Pastel
    )
    return style_fig(fig)

def plot_pollution_heatmap(df, pollutants):
    # Ensure columns exist
    valid_cols = [p for p in pollutants if p in df.columns]
    city_avgs = df.groupby('City')[valid_cols].mean().reset_index()
    city_avgs = city_avgs.melt(id_vars='City', var_name='Pollutant', value_name='Concentration')
    
    fig = px.density_heatmap(
        city_avgs, x='Pollutant', y='City', z='Concentration', 
        color_continuous_scale='Inferno', 
        title="Cross-City Pollution Heatmap"
    )
    return style_fig(fig)

def plot_correlation_heatmap(df, pollutants):
    valid_cols = [p for p in pollutants if p in df.columns]
    corr = df[valid_cols].corr()
    fig = px.imshow(
        corr, text_auto=".2f", aspect="auto",
        color_continuous_scale='RdBu_r', 
        title="Pollutant Correlation Matrix"
    )
    return style_fig(fig)

def plot_anomaly_frequency(df):
    anomalies = df[df.get('predicted_source', 'Normal') != 'Normal']
    counts = anomalies['City'].value_counts().reset_index()
    counts.columns = ['City', 'Anomaly Count']
    
    fig = px.bar(
        counts, x='City', y='Anomaly Count', 
        color='Anomaly Count', color_continuous_scale='Reds', 
        title="Anomalies Detected per City"
    )
    return style_fig(fig)

def plot_gauge_chart(score):
    fig = go.Figure(go.Indicator(
        mode = "gauge+number",
        value = score,
        domain = {'x': [0, 1], 'y': [0, 1]},
        title = {'text': "Calculated Health Risk"},
        gauge = {
            'axis': {'range': [None, 10]},
            'bar': {'color': "rgba(255,255,255,0.7)"},
            'steps' : [
                {'range': [0, 3], 'color': "#00cc66"},
                {'range': [3, 7], 'color': "#ffcc00"},
                {'range': [7, 10], 'color': "#ff3300"}],
            'threshold' : {'line': {'color': "white", 'width': 4}, 'thickness': 0.75, 'value': score}
        }
    ))
    fig.update_layout(
        height=300, 
        margin=dict(l=20, r=20, t=50, b=20), 
        paper_bgcolor="rgba(0,0,0,0)", 
        font={'color': "white"}
    )
    return fig
