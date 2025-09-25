import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd
import streamlit as st
from typing import Dict, List, Optional
import numpy as np

def create_qoq_trend_chart(df: pd.DataFrame, metric_name: str, client_filter: Optional[str] = None) -> go.Figure:
    """Create quarter-over-quarter trend chart for a specific metric"""
    try:
        # Filter data for the specific metric
        chart_data = df[df['metric_name'] == metric_name].copy()
        
        if client_filter and client_filter != "All Clients":
            chart_data = chart_data[chart_data['client_name'] == client_filter]
        
        if chart_data.empty:
            fig = go.Figure()
            fig.add_annotation(
                text="No data available for the selected filters",
                xref="paper", yref="paper",
                x=0.5, y=0.5, xanchor='center', yanchor='middle',
                showarrow=False, font=dict(size=16)
            )
            return fig
        
        # Create period labels
        chart_data['period_label'] = chart_data['year'].astype(str) + ' Q' + chart_data['quarter'].astype(str)
        chart_data = chart_data.sort_values(['year', 'quarter'])
        
        # Create the chart
        if client_filter and client_filter != "All Clients":
            # Single client line chart
            fig = px.line(
                chart_data, 
                x='period_label', 
                y='metric_value',
                title=f'{metric_name} - {client_filter}',
                markers=True
            )
        else:
            # Multiple clients line chart
            fig = px.line(
                chart_data, 
                x='period_label', 
                y='metric_value',
                color='client_name',
                title=f'{metric_name} - All Clients',
                markers=True
            )
        
        # Update layout
        fig.update_layout(
            xaxis_title="Quarter",
            yaxis_title="Value",
            hovermode='x unified',
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="right",
                x=1
            )
        )
        
        # Add units to y-axis title if available
        if not chart_data['metric_unit'].isna().all() and chart_data['metric_unit'].iloc[0]:
            fig.update_layout(yaxis_title=f"Value ({chart_data['metric_unit'].iloc[0]})")
        
        return fig
        
    except Exception as e:
        st.error(f"Error creating trend chart: {e}")
        return go.Figure()

def create_client_comparison_chart(df: pd.DataFrame, metric_name: str, quarter: int, year: int) -> go.Figure:
    """Create bar chart comparing clients for a specific metric in a given quarter"""
    try:
        # Filter data
        chart_data = df[
            (df['metric_name'] == metric_name) & 
            (df['quarter'] == quarter) & 
            (df['year'] == year)
        ].copy()
        
        if chart_data.empty:
            fig = go.Figure()
            fig.add_annotation(
                text="No data available for the selected period",
                xref="paper", yref="paper",
                x=0.5, y=0.5, xanchor='center', yanchor='middle',
                showarrow=False, font=dict(size=16)
            )
            return fig
        
        # Sort by metric value
        chart_data = chart_data.sort_values('metric_value', ascending=True)
        
        # Create bar chart
        fig = px.bar(
            chart_data,
            x='metric_value',
            y='client_name',
            orientation='h',
            title=f'{metric_name} - {year} Q{quarter} Client Comparison',
            color='metric_value',
            color_continuous_scale='Viridis'
        )
        
        # Update layout
        fig.update_layout(
            xaxis_title=f"Value ({chart_data['metric_unit'].iloc[0] if not chart_data['metric_unit'].isna().all() else ''})",
            yaxis_title="Client",
            showlegend=False,
            height=max(400, len(chart_data) * 30)
        )
        
        return fig
        
    except Exception as e:
        st.error(f"Error creating comparison chart: {e}")
        return go.Figure()

def create_metric_distribution_chart(df: pd.DataFrame, metric_name: str) -> go.Figure:
    """Create histogram showing distribution of a metric across all clients and periods"""
    try:
        # Filter data
        chart_data = df[df['metric_name'] == metric_name].copy()
        
        if chart_data.empty:
            fig = go.Figure()
            fig.add_annotation(
                text="No data available",
                xref="paper", yref="paper",
                x=0.5, y=0.5, xanchor='center', yanchor='middle',
                showarrow=False, font=dict(size=16)
            )
            return fig
        
        # Create histogram
        fig = px.histogram(
            chart_data,
            x='metric_value',
            nbins=20,
            title=f'{metric_name} - Value Distribution',
            marginal='box'
        )
        
        # Update layout
        fig.update_layout(
            xaxis_title=f"Value ({chart_data['metric_unit'].iloc[0] if not chart_data['metric_unit'].isna().all() else ''})",
            yaxis_title="Frequency"
        )
        
        return fig
        
    except Exception as e:
        st.error(f"Error creating distribution chart: {e}")
        return go.Figure()

def create_heatmap_chart(df: pd.DataFrame, metric_name: str) -> go.Figure:
    """Create heatmap showing metric values across clients and quarters"""
    try:
        # Filter and prepare data
        chart_data = df[df['metric_name'] == metric_name].copy()
        
        if chart_data.empty:
            fig = go.Figure()
            fig.add_annotation(
                text="No data available",
                xref="paper", yref="paper",
                x=0.5, y=0.5, xanchor='center', yanchor='middle',
                showarrow=False, font=dict(size=16)
            )
            return fig
        
        # Create period labels and pivot
        chart_data['period'] = chart_data['year'].astype(str) + ' Q' + chart_data['quarter'].astype(str)
        
        # Pivot data for heatmap
        heatmap_data = chart_data.pivot(
            index='client_name', 
            columns='period', 
            values='metric_value'
        )
        
        if heatmap_data.empty:
            fig = go.Figure()
            fig.add_annotation(
                text="Insufficient data for heatmap",
                xref="paper", yref="paper",
                x=0.5, y=0.5, xanchor='center', yanchor='middle',
                showarrow=False, font=dict(size=16)
            )
            return fig
        
        # Create heatmap
        fig = go.Figure(data=go.Heatmap(
            z=heatmap_data.values,
            x=heatmap_data.columns,
            y=heatmap_data.index,
            colorscale='Viridis',
            text=heatmap_data.values,
            texttemplate="%{text:.1f}",
            textfont={"size": 10},
        ))
        
        fig.update_layout(
            title=f'{metric_name} - Client Performance Heatmap',
            xaxis_title="Quarter",
            yaxis_title="Client"
        )
        
        return fig
        
    except Exception as e:
        st.error(f"Error creating heatmap: {e}")
        return go.Figure()

def create_summary_dashboard(df: pd.DataFrame) -> go.Figure:
    """Create a summary dashboard with multiple metrics"""
    try:
        if df.empty:
            fig = go.Figure()
            fig.add_annotation(
                text="No data available",
                xref="paper", yref="paper",
                x=0.5, y=0.5, xanchor='center', yanchor='middle',
                showarrow=False, font=dict(size=16)
            )
            return fig
        
        # Get unique metrics
        unique_metrics = df['metric_name'].unique()[:4]  # Limit to 4 for layout
        
        if len(unique_metrics) == 0:
            fig = go.Figure()
            fig.add_annotation(
                text="No metrics found",
                xref="paper", yref="paper",
                x=0.5, y=0.5, xanchor='center', yanchor='middle',
                showarrow=False, font=dict(size=16)
            )
            return fig
        
        # Create subplots
        rows = 2
        cols = 2 if len(unique_metrics) > 1 else 1
        
        fig = make_subplots(
            rows=rows, 
            cols=cols,
            subplot_titles=unique_metrics,
            specs=[[{"secondary_y": False}] * cols] * rows
        )
        
        # Add traces for each metric
        for i, metric in enumerate(unique_metrics):
            row = (i // cols) + 1
            col = (i % cols) + 1
            
            metric_data = df[df['metric_name'] == metric].copy()
            metric_data['period'] = metric_data['year'].astype(str) + ' Q' + metric_data['quarter'].astype(str)
            
            # Aggregate by period (average across clients)
            period_avg = metric_data.groupby('period')['metric_value'].mean().reset_index()
            period_avg = period_avg.sort_values('period')
            
            fig.add_trace(
                go.Scatter(
                    x=period_avg['period'],
                    y=period_avg['metric_value'],
                    mode='lines+markers',
                    name=metric,
                    showlegend=False
                ),
                row=row, col=col
            )
        
        fig.update_layout(
            title="Metrics Overview Dashboard",
            height=600,
            showlegend=False
        )
        
        return fig
        
    except Exception as e:
        st.error(f"Error creating summary dashboard: {e}")
        return go.Figure()

def create_qoq_change_chart(df: pd.DataFrame, metric_name: str, client_filter: Optional[str] = None) -> go.Figure:
    """Create quarter-over-quarter percentage change chart"""
    try:
        from utils.data_processing import calculate_qoq_change
        
        # Calculate QoQ changes
        qoq_data = calculate_qoq_change(df, metric_name, client_filter)
        
        if qoq_data.empty:
            fig = go.Figure()
            fig.add_annotation(
                text="Insufficient data for QoQ analysis",
                xref="paper", yref="paper",
                x=0.5, y=0.5, xanchor='center', yanchor='middle',
                showarrow=False, font=dict(size=16)
            )
            return fig
        
        # Create period labels
        qoq_data['period_label'] = qoq_data['year'].astype(str) + ' Q' + qoq_data['quarter'].astype(str)
        qoq_data = qoq_data.sort_values(['year', 'quarter'])
        
        # Create the chart
        if client_filter and client_filter != "All Clients":
            fig = go.Figure()
            
            fig.add_trace(go.Bar(
                x=qoq_data['period_label'],
                y=qoq_data['qoq_change_percent'],
                name='QoQ Change %',
                marker_color=['red' if x < 0 else 'green' for x in qoq_data['qoq_change_percent']]
            ))
            
            title = f'{metric_name} - QoQ Change % - {client_filter}'
        else:
            fig = px.bar(
                qoq_data,
                x='period_label',
                y='qoq_change_percent',
                color='client_name',
                title=f'{metric_name} - QoQ Change % - All Clients',
                barmode='group'
            )
            title = f'{metric_name} - QoQ Change % - All Clients'
        
        fig.update_layout(
            title=title,
            xaxis_title="Quarter",
            yaxis_title="QoQ Change (%)",
            hovermode='x unified'
        )
        
        # Add zero line
        fig.add_hline(y=0, line_dash="dash", line_color="gray", annotation_text="No Change")
        
        return fig
        
    except Exception as e:
        st.error(f"Error creating QoQ change chart: {e}")
        return go.Figure()
