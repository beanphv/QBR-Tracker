import streamlit as st
import pandas as pd
import plotly.express as px
from database import get_client_metrics, get_all_clients, get_available_quarters_years, get_metric_types
from utils.config import load_metrics_config, get_metric_display_name
from utils.chart_utils import (
    create_qoq_trend_chart, 
    create_client_comparison_chart, 
    create_summary_dashboard,
    create_qoq_change_chart,
    create_heatmap_chart
)
from utils.data_processing import export_to_csv, get_summary_statistics

def render_dashboard():
    """Render the main dashboard view"""
    
    st.header("📊 Dashboard - Quarter-over-Quarter Metrics")
    
    # Load data
    clients = get_all_clients()
    quarters, years = get_available_quarters_years()
    metric_types = get_metric_types()
    
    if not clients:
        st.warning("No clients found. Please upload data first.")
        return
    
    # Sidebar filters
    st.sidebar.header("Filters")
    
    # Client selector
    client_options = ["All Clients"] + [client['client_name'] for client in clients]
    selected_client = st.sidebar.selectbox("Select Client", client_options, key="dashboard_client")
    
    # Time period filters
    if years:
        selected_years = st.sidebar.multiselect("Select Years", years, default=years[:2] if len(years) >= 2 else years, key="dashboard_years")
    else:
        selected_years = []
        st.sidebar.warning("No data available")
    
    if quarters:
        selected_quarters = st.sidebar.multiselect("Select Quarters", quarters, default=quarters, key="dashboard_quarters")
    else:
        selected_quarters = []
    
    # Metric type filter (restrict to configured types if available)
    config = load_metrics_config()
    configured_types = list(config.get('metric_types', {}).keys())
    type_options = [t for t in metric_types if t in configured_types] if configured_types else metric_types
    if type_options:
        selected_metric_types = st.sidebar.multiselect("Select Metric Types", type_options, default=type_options, key="dashboard_metric_types")
    else:
        selected_metric_types = []
    
    # Load metrics data based on filters
    client_id = None
    if selected_client != "All Clients":
        client_id = next((c['client_id'] for c in clients if c['client_name'] == selected_client), None)
    
    # Get filtered data
    metrics_df = get_client_metrics(client_id=client_id)
    
    if not metrics_df.empty:
        # Apply additional filters
        if selected_years:
            metrics_df = metrics_df[metrics_df['year'].isin(selected_years)]
        if selected_quarters:
            metrics_df = metrics_df[metrics_df['quarter'].isin(selected_quarters)]
        if selected_metric_types:
            metrics_df = metrics_df[metrics_df['metric_type'].isin(selected_metric_types)]
    
    if metrics_df.empty:
        st.warning("No data available for the selected filters.")
        return
    
    # Display key metrics summary
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Total Clients", metrics_df['client_name'].nunique())
    
    with col2:
        st.metric("Total Metrics", len(metrics_df))
    
    with col3:
        latest_quarter = metrics_df.loc[metrics_df['year'].idxmax()]
        st.metric("Latest Period", f"{latest_quarter['year']} Q{latest_quarter['quarter']}")
    
    with col4:
        st.metric("Metric Types", metrics_df['metric_type'].nunique())
    
    st.markdown("---")
    
    # Chart selection tabs
    tab1, tab2, tab3, tab4 = st.tabs(["📈 Trends", "📊 Comparisons", "🔥 Heatmaps", "📋 Data Tables"])
    
    with tab1:
        st.subheader("Metric Trends Over Time")
        
        # Metric selector for trends
        # Use display names already stored; keep as is
        available_metrics = sorted(metrics_df['metric_name'].unique())
        selected_metric_for_trend = st.selectbox("Select Metric for Trend Analysis", available_metrics, key="trend_metric")
        
        if selected_metric_for_trend:
            col1, col2 = st.columns(2)
            
            with col1:
                st.subheader("Value Trend")
                trend_chart = create_qoq_trend_chart(metrics_df, selected_metric_for_trend, selected_client)
                st.plotly_chart(trend_chart, use_container_width=True)
            
            with col2:
                st.subheader("Quarter-over-Quarter Change")
                qoq_chart = create_qoq_change_chart(metrics_df, selected_metric_for_trend, selected_client)
                st.plotly_chart(qoq_chart, use_container_width=True)
    
    with tab2:
        st.subheader("Client Comparisons")
        
        # Period selector for comparison
        comparison_col1, comparison_col2, comparison_col3 = st.columns(3)
        
        with comparison_col1:
            comparison_year = st.selectbox("Year", sorted(metrics_df['year'].unique(), reverse=True), key="comparison_year")
        
        with comparison_col2:
            comparison_quarter = st.selectbox("Quarter", sorted(metrics_df['quarter'].unique()), key="comparison_quarter")
        
        with comparison_col3:
            comparison_metric = st.selectbox("Metric", available_metrics, key="comparison_metric")
        
        if comparison_year and comparison_quarter and comparison_metric:
            comparison_chart = create_client_comparison_chart(metrics_df, comparison_metric, comparison_quarter, comparison_year)
            st.plotly_chart(comparison_chart, use_container_width=True)
    
    with tab3:
        st.subheader("Performance Heatmaps")
        
        heatmap_metric = st.selectbox("Select Metric for Heatmap", available_metrics, key="heatmap_metric")
        
        if heatmap_metric:
            heatmap_chart = create_heatmap_chart(metrics_df, heatmap_metric)
            st.plotly_chart(heatmap_chart, use_container_width=True)
    
    with tab4:
        st.subheader("Data Tables")
        
        # Summary statistics
        st.write("**Summary Statistics**")
        summary_stats = get_summary_statistics(metrics_df, ['metric_type', 'metric_name'])
        if not summary_stats.empty:
            st.dataframe(summary_stats, use_container_width=True)
        
        st.markdown("---")
        
        # Detailed data table
        st.write("**Detailed Metrics Data**")
        
        # Add search functionality
        search_term = st.text_input("Search in data", key="dashboard_search")
        
        display_df = metrics_df.copy()
        if search_term:
            display_df = display_df[
                display_df.astype(str).apply(
                    lambda x: x.str.contains(search_term, case=False, na=False)
                ).any(axis=1)
            ]
        
        # Display data with sorting
        st.dataframe(
            display_df[['client_name', 'year', 'quarter', 'metric_type', 'metric_name', 'metric_value', 'metric_unit']],
            use_container_width=True
        )
        
        # Export functionality
        if not display_df.empty:
            st.markdown("---")
            export_col1, export_col2 = st.columns(2)
            
            with export_col1:
                if st.button("Export Filtered Data to CSV", key="dashboard_export"):
                    csv_data = export_to_csv(display_df)
                    if csv_data:
                        st.download_button(
                            label="Download CSV",
                            data=csv_data.getvalue(),
                            file_name=f"dashboard_metrics_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}.csv",
                            mime="text/csv"
                        )
            
            with export_col2:
                st.info(f"Displaying {len(display_df)} of {len(metrics_df)} total records")
    
    # Overview dashboard at the bottom
    st.markdown("---")
    st.subheader("📊 Overview Dashboard")
    overview_chart = create_summary_dashboard(metrics_df)
    st.plotly_chart(overview_chart, use_container_width=True)
