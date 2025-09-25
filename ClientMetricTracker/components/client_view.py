import streamlit as st
import pandas as pd
from database import get_client_metrics, get_all_clients, get_available_quarters_years, get_metric_types
from utils.config import load_metrics_config
from utils.chart_utils import (
    create_qoq_trend_chart, 
    create_qoq_change_chart,
    create_metric_distribution_chart
)
from utils.data_processing import export_to_csv, get_summary_statistics, calculate_qoq_change

def render_client_view():
    """Render the individual client view"""
    
    st.header("👤 Client View - Individual Performance Analysis")
    
    # Load clients
    clients = get_all_clients()
    
    if not clients:
        st.warning("No clients found. Please upload data first.")
        return
    
    # Client selection
    client_options = [client['client_name'] for client in clients]
    selected_client = st.selectbox("Select Client", client_options, key="client_view_selector")
    
    if not selected_client:
        return
    
    # Get selected client ID
    client_id = next((c['client_id'] for c in clients if c['client_name'] == selected_client), None)
    
    if not client_id:
        st.error("Client not found.")
        return
    
    # Load client metrics
    client_metrics = get_client_metrics(client_id=client_id)
    
    if client_metrics.empty:
        st.warning(f"No metrics data found for {selected_client}.")
        return
    
    # Sidebar filters for client view
    st.sidebar.header("Client Filters")
    
    # Time period filters
    available_years = sorted(client_metrics['year'].unique(), reverse=True)
    available_quarters = sorted(client_metrics['quarter'].unique())
    config = load_metrics_config()
    configured_types = list(config.get('metric_types', {}).keys())
    available_metric_types = sorted([t for t in client_metrics['metric_type'].unique() if t in configured_types])
    
    selected_years = st.sidebar.multiselect("Years", available_years, default=available_years, key="client_years")
    selected_quarters = st.sidebar.multiselect("Quarters", available_quarters, default=available_quarters, key="client_quarters")
    selected_metric_types = st.sidebar.multiselect("Metric Types", available_metric_types, default=available_metric_types, key="client_metric_types")
    
    # Apply filters
    filtered_metrics = client_metrics.copy()
    if selected_years:
        filtered_metrics = filtered_metrics[filtered_metrics['year'].isin(selected_years)]
    if selected_quarters:
        filtered_metrics = filtered_metrics[filtered_metrics['quarter'].isin(selected_quarters)]
    if selected_metric_types:
        filtered_metrics = filtered_metrics[filtered_metrics['metric_type'].isin(selected_metric_types)]
    
    if filtered_metrics.empty:
        st.warning("No data available for the selected filters.")
        return
    
    # Client overview metrics
    st.subheader(f"📊 {selected_client} - Performance Overview")
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Total Metrics", len(filtered_metrics))
    
    with col2:
        periods = filtered_metrics[['year', 'quarter']].drop_duplicates()
        st.metric("Reporting Periods", len(periods))
    
    with col3:
        latest_data = filtered_metrics.loc[filtered_metrics['year'].idxmax()]
        st.metric("Latest Period", f"{latest_data['year']} Q{latest_data['quarter']}")
    
    with col4:
        st.metric("Metric Categories", filtered_metrics['metric_type'].nunique())
    
    st.markdown("---")
    
    # Tabs for different views
    tab1, tab2, tab3, tab4, tab5 = st.tabs(["📈 Performance Trends", "📊 QoQ Analysis", "📋 Metrics Table", "📤 Export", "📈 Distributions"])
    
    with tab1:
        st.subheader("Performance Trends")
        
        # Metric selector
        available_metrics = sorted(filtered_metrics['metric_name'].unique())
        
        if len(available_metrics) > 1:
            metrics_to_plot = st.multiselect(
                "Select Metrics to Display", 
                available_metrics, 
                default=available_metrics[:3] if len(available_metrics) >= 3 else available_metrics,
                key="client_trend_metrics"
            )
        else:
            metrics_to_plot = available_metrics
        
        # Create trend charts
        for metric in metrics_to_plot:
            st.write(f"**{metric}**")
            trend_chart = create_qoq_trend_chart(filtered_metrics, metric, selected_client)
            st.plotly_chart(trend_chart, use_container_width=True)
    
    with tab2:
        st.subheader("Quarter-over-Quarter Analysis")
        
        qoq_metric = st.selectbox("Select Metric for QoQ Analysis", available_metrics, key="client_qoq_metric")
        
        if qoq_metric:
            col1, col2 = st.columns(2)
            
            with col1:
                st.write("**QoQ Change Chart**")
                qoq_chart = create_qoq_change_chart(filtered_metrics, qoq_metric, selected_client)
                st.plotly_chart(qoq_chart, use_container_width=True)
            
            with col2:
                st.write("**QoQ Change Data**")
                qoq_data = calculate_qoq_change(filtered_metrics, qoq_metric, selected_client)
                
                if not qoq_data.empty:
                    # Format the data for display
                    display_qoq = qoq_data[['year', 'quarter', 'current_value', 'previous_value', 'qoq_change_percent']].copy()
                    display_qoq['qoq_change_percent'] = display_qoq['qoq_change_percent'].round(2)
                    display_qoq.columns = ['Year', 'Quarter', 'Current Value', 'Previous Value', 'QoQ Change (%)']
                    
                    st.dataframe(display_qoq, use_container_width=True)
                    
                    # Summary statistics for QoQ changes
                    avg_change = qoq_data['qoq_change_percent'].mean()
                    if pd.notna(avg_change):
                        change_color = "green" if avg_change > 0 else "red"
                        st.markdown(f"**Average QoQ Change:** <span style='color:{change_color}'>{avg_change:.2f}%</span>", unsafe_allow_html=True)
                else:
                    st.info("Insufficient data for QoQ analysis (need at least 2 periods)")
    
    with tab3:
        st.subheader("Detailed Metrics Table")
        
        # Search functionality
        search_term = st.text_input("Search metrics", key="client_search")
        
        display_data = filtered_metrics.copy()
        if search_term:
            display_data = display_data[
                display_data.astype(str).apply(
                    lambda x: x.str.contains(search_term, case=False, na=False)
                ).any(axis=1)
            ]
        
        # Sort options
        sort_col1, sort_col2 = st.columns(2)
        with sort_col1:
            sort_by = st.selectbox("Sort by", ['year', 'quarter', 'metric_type', 'metric_name', 'metric_value'], key="client_sort")
        with sort_col2:
            sort_order = st.selectbox("Order", ['Descending', 'Ascending'], key="client_sort_order")
        
        ascending = sort_order == 'Ascending'
        display_data = display_data.sort_values(sort_by, ascending=ascending)
        
        # Display table
        st.dataframe(
            display_data[['year', 'quarter', 'metric_type', 'metric_name', 'metric_value', 'metric_unit', 'notes']],
            use_container_width=True
        )
        
        # Summary statistics
        st.markdown("---")
        st.write("**Summary Statistics by Metric**")
        summary_stats = get_summary_statistics(display_data, ['metric_type', 'metric_name'])
        if not summary_stats.empty:
            st.dataframe(summary_stats, use_container_width=True)
    
    with tab4:
        st.subheader("Export Client Report")
        
        export_col1, export_col2 = st.columns(2)
        
        with export_col1:
            st.write("**Export Options**")
            
            include_summary = st.checkbox("Include Summary Statistics", value=True, key="client_include_summary")
            include_qoq = st.checkbox("Include QoQ Analysis", value=True, key="client_include_qoq")
            
            if st.button("Generate Export Data", key="client_generate_export"):
                export_data = []
                
                # Main metrics data
                main_data = filtered_metrics[['year', 'quarter', 'metric_type', 'metric_name', 'metric_value', 'metric_unit', 'notes']].copy()
                main_data['data_type'] = 'metrics'
                export_data.append(main_data)
                
                # Summary statistics
                if include_summary:
                    summary_stats = get_summary_statistics(filtered_metrics, ['metric_type', 'metric_name'])
                    if not summary_stats.empty:
                        summary_stats['data_type'] = 'summary'
                        # Align columns
                        for col in main_data.columns:
                            if col not in summary_stats.columns:
                                summary_stats[col] = ''
                        export_data.append(summary_stats[main_data.columns])
                
                # QoQ analysis
                if include_qoq:
                    for metric in available_metrics[:5]:  # Limit to first 5 metrics
                        qoq_data = calculate_qoq_change(filtered_metrics, metric, selected_client)
                        if not qoq_data.empty:
                            qoq_export = pd.DataFrame({
                                'year': qoq_data['year'],
                                'quarter': qoq_data['quarter'],
                                'metric_type': 'QoQ_Analysis',
                                'metric_name': f"{metric}_QoQ_Change",
                                'metric_value': qoq_data['qoq_change_percent'],
                                'metric_unit': 'percent',
                                'notes': f"QoQ change for {metric}",
                                'data_type': 'qoq_analysis'
                            })
                            export_data.append(qoq_export)
                
                if export_data:
                    combined_export = pd.concat(export_data, ignore_index=True)
                    st.session_state.client_export_data = combined_export
                    st.success("Export data generated successfully!")
        
        with export_col2:
            st.write("**Download**")
            
            if 'client_export_data' in st.session_state:
                csv_data = export_to_csv(st.session_state.client_export_data)
                if csv_data:
                    filename = f"{selected_client.replace(' ', '_')}_report_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}.csv"
                    
                    st.download_button(
                        label="📥 Download Client Report (CSV)",
                        data=csv_data.getvalue(),
                        file_name=filename,
                        mime="text/csv",
                        key="client_download_csv"
                    )
                    
                    st.info(f"Report includes {len(st.session_state.client_export_data)} records")
            else:
                st.info("Generate export data first to enable download")
    
    with tab5:
        st.subheader("Metric Distributions")
        
        dist_metric = st.selectbox("Select Metric for Distribution Analysis", available_metrics, key="client_dist_metric")
        
        if dist_metric:
            distribution_chart = create_metric_distribution_chart(filtered_metrics, dist_metric)
            st.plotly_chart(distribution_chart, use_container_width=True)
            
            # Show some statistics
            metric_data = filtered_metrics[filtered_metrics['metric_name'] == dist_metric]['metric_value']
            
            if not metric_data.empty:
                col1, col2, col3 = st.columns(3)
                
                with col1:
                    st.metric("Average", f"{metric_data.mean():.2f}")
                
                with col2:
                    st.metric("Median", f"{metric_data.median():.2f}")
                
                with col3:
                    st.metric("Std Deviation", f"{metric_data.std():.2f}")
