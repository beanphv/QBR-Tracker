import streamlit as st
import pandas as pd
from database import get_all_clients, insert_client, insert_metrics, get_client_metrics
from utils.data_processing import (
    process_uploaded_file, 
    validate_metrics_data, 
    standardize_metrics_data,
    prepare_metrics_for_database
)
from utils.data_transformer import (
    process_uploaded_excel_intelligently,
    create_sample_quarterly_metrics
)

def render_data_upload():
    """Render the data upload interface"""
    
    st.header("📤 Data Upload - Import Quarterly Metrics")
    
    # Check user permissions
    if st.session_state.get('user_role') != 'Admin':
        st.error("⚠️ Access denied. Data upload is restricted to Admin users only.")
        return
    
    # Upload instructions
    with st.expander("📋 Upload Instructions", expanded=False):
        st.markdown("""
        **Required Columns:**
        - `client_name`: Name of the client
        - `quarter`: Quarter number (1-4)
        - `year`: Year (e.g., 2024)
        - `metric_type`: Category of metric (e.g., Financial, Operational)
        - `metric_name`: Name of the specific metric
        - `metric_value`: Numeric value of the metric
        
        **Optional Columns:**
        - `metric_unit`: Unit of measurement (e.g., $, %, count)
        - `notes`: Additional notes or comments
        
        **Supported Formats:**
        - CSV files (.csv)
        - Excel files (.xlsx, .xls)
        
        **Notes:**
        - For Excel files, all sheets will be processed
        - Duplicate records (same client, quarter, year, metric type, and metric name) will be updated
        - Client names will be automatically created if they don't exist
        """)
    
    # Data source selection
    st.subheader("1. Select Data Source")
    
    data_source = st.radio(
        "Choose how to add data:",
        ["Upload File", "Generate Sample Data"],
        help="Upload your own file or generate sample data for testing"
    )
    
    if data_source == "Upload File":
        uploaded_file = st.file_uploader(
            "Choose a CSV or Excel file",
            type=['csv', 'xlsx', 'xls'],
            help="Upload your quarterly metrics data file"
        )
    else:
        uploaded_file = None
        if st.button("Generate Sample Quarterly Metrics", key="generate_sample"):
            with st.spinner("Generating sample data..."):
                sample_df = create_sample_quarterly_metrics()
                st.session_state.sample_data = sample_df
            st.success("Sample data generated successfully!")
            st.rerun()
    
    # Handle both uploaded files and sample data
    df = None
    
    if uploaded_file is not None:
        # Process the uploaded file
        with st.spinner("Processing uploaded file..."):
            df = process_uploaded_excel_intelligently(uploaded_file)
    elif data_source == "Generate Sample Data" and 'sample_data' in st.session_state:
        df = st.session_state.sample_data
        st.info("Using generated sample data")
    
    if df is not None:
        st.success(f"Data processed successfully! Found {len(df)} records.")
        
        # Display file preview
        st.subheader("2. Data Preview")
        
        preview_rows = st.slider("Number of rows to preview", 5, min(50, len(df)), 10)
        st.dataframe(df.head(preview_rows), use_container_width=True)
        
        # Data validation
        st.subheader("3. Data Validation")
        
        with st.spinner("Validating data..."):
            is_valid, validation_errors = validate_metrics_data(df)
        
        if is_valid:
            st.success("✅ Data validation passed!")
            
            # Standardize data
            with st.spinner("Standardizing data..."):
                standardized_df = standardize_metrics_data(df)
            
            # Show data summary
            st.subheader("4. Data Summary")
            
            col1, col2, col3, col4 = st.columns(4)
            
            with col1:
                st.metric("Total Records", len(standardized_df))
            
            with col2:
                st.metric("Unique Clients", standardized_df['client_name'].nunique())
            
            with col3:
                quarters_years = standardized_df[['quarter', 'year']].drop_duplicates()
                st.metric("Periods", len(quarters_years))
            
            with col4:
                st.metric("Metric Types", standardized_df['metric_type'].nunique())
                
                # Detailed breakdown
                tab1, tab2, tab3 = st.tabs(["📊 Clients", "📅 Periods", "📈 Metrics"])
                
                with tab1:
                    client_summary = standardized_df['client_name'].value_counts()
                    st.write("**Records per Client:**")
                    st.dataframe(client_summary.reset_index().rename(columns={'index': 'Client', 'client_name': 'Record Count'}))
                
                with tab2:
                    period_summary = standardized_df.groupby(['year', 'quarter']).size().reset_index(name='Record Count')
                    period_summary['Period'] = period_summary['year'].astype(str) + ' Q' + period_summary['quarter'].astype(str)
                    st.write("**Records per Period:**")
                    st.dataframe(period_summary[['Period', 'Record Count']])
                
                with tab3:
                    metric_summary = standardized_df.groupby(['metric_type', 'metric_name']).size().reset_index(name='Record Count')
                    st.write("**Records per Metric:**")
                    st.dataframe(metric_summary)
                
                # Upload confirmation and options
                st.subheader("5. Upload Options")
                
                # Conflict resolution
                st.write("**Conflict Resolution:**")
                conflict_resolution = st.radio(
                    "What should happen if duplicate records are found?",
                    ["Update existing records", "Skip duplicate records"],
                    help="Duplicates are identified by: client + quarter + year + metric type + metric name"
                )
                
                # Final confirmation
                st.markdown("---")
                confirm_upload = st.checkbox(
                    f"I confirm uploading {len(standardized_df)} records to the database",
                    help="This action will modify the database"
                )
                
                upload_col1, upload_col2 = st.columns(2)
                
                with upload_col1:
                    if st.button("🚀 Upload Data", disabled=not confirm_upload, key="upload_data_btn"):
                        if confirm_upload:
                            upload_data_to_database(standardized_df, conflict_resolution)
                        else:
                            st.error("Please confirm the upload to proceed.")
                
                with upload_col2:
                    if st.button("❌ Cancel Upload", key="cancel_upload_btn"):
                        st.rerun()
        
        else:
            st.error("❌ Data validation failed!")
            st.write("**Validation Errors:**")
            for error in validation_errors:
                st.error(f"• {error}")
            
            st.info("Please fix the errors in your data file and try uploading again.")
    
    else:
        if data_source == "Upload File":
            st.info("Please upload a file to continue.")
        else:
            st.info("Click 'Generate Sample Data' to create test data.")
    
    # Current data overview
    st.markdown("---")
    st.subheader("📊 Current Database Overview")
    
    # Load current clients and metrics
    clients = get_all_clients()
    
    if clients:
        current_metrics = get_client_metrics()
        
        if not current_metrics.empty:
            overview_col1, overview_col2, overview_col3 = st.columns(3)
            
            with overview_col1:
                st.metric("Total Clients", len(clients))
            
            with overview_col2:
                st.metric("Total Metrics", len(current_metrics))
            
            with overview_col3:
                periods = current_metrics[['quarter', 'year']].drop_duplicates()
                st.metric("Reporting Periods", len(periods))
            
            # Recent uploads (last 10 records by created_at)
            st.write("**Recent Data (Last 10 Records):**")
            recent_data = current_metrics.sort_values('created_at', ascending=False).head(10)
            st.dataframe(
                recent_data[['client_name', 'year', 'quarter', 'metric_type', 'metric_name', 'metric_value', 'created_at']],
                use_container_width=True
            )
        else:
            st.info("No metrics data found in the database.")
    else:
        st.info("No clients found in the database. Upload some data to get started!")

def upload_data_to_database(df: pd.DataFrame, conflict_resolution: str):
    """Upload processed data to the database"""
    
    progress_bar = st.progress(0)
    status_text = st.empty()
    
    try:
        # Step 1: Create or get clients
        status_text.text("Processing clients...")
        progress_bar.progress(10)
        
        # Get existing clients
        existing_clients = get_all_clients()
        client_mapping = {client['client_name']: client['client_id'] for client in existing_clients}
        
        # Insert new clients
        unique_clients = df['client_name'].unique()
        new_clients = []
        
        for client_name in unique_clients:
            if client_name not in client_mapping:
                try:
                    client_id = insert_client(client_name)
                    client_mapping[client_name] = client_id
                    new_clients.append(client_name)
                except Exception as e:
                    st.error(f"Failed to create client '{client_name}': {e}")
                    return
        
        if new_clients:
            st.success(f"Created {len(new_clients)} new clients: {', '.join(new_clients)}")
        
        progress_bar.progress(30)
        
        # Step 2: Prepare metrics data
        status_text.text("Preparing metrics data...")
        
        metrics_data = prepare_metrics_for_database(df, client_mapping)
        
        if not metrics_data:
            st.error("No valid metrics data to upload.")
            return
        
        progress_bar.progress(50)
        
        # Step 3: Insert metrics
        status_text.text("Uploading metrics to database...")
        
        # Split into batches for better performance
        batch_size = 100
        total_batches = len(metrics_data) // batch_size + (1 if len(metrics_data) % batch_size > 0 else 0)
        uploaded_count = 0
        
        for i in range(0, len(metrics_data), batch_size):
            batch = metrics_data[i:i + batch_size]
            
            if insert_metrics(batch):
                uploaded_count += len(batch)
                progress = 50 + (50 * (i + batch_size) // len(metrics_data))
                progress_bar.progress(min(progress, 100))
                status_text.text(f"Uploaded {uploaded_count} of {len(metrics_data)} records...")
            else:
                st.error(f"Failed to upload batch starting at record {i + 1}")
                return
        
        progress_bar.progress(100)
        status_text.text("Upload completed successfully!")
        
        # Success message
        st.success(f"✅ Successfully uploaded {uploaded_count} metrics records!")
        
        # Summary of upload
        summary_col1, summary_col2, summary_col3 = st.columns(3)
        
        with summary_col1:
            st.metric("Records Uploaded", uploaded_count)
        
        with summary_col2:
            st.metric("New Clients Created", len(new_clients))
        
        with summary_col3:
            unique_periods = df[['quarter', 'year']].drop_duplicates()
            st.metric("Periods Updated", len(unique_periods))
        
        # Clear the upload form
        st.balloons()
        
        # Auto-refresh after successful upload
        st.info("Data uploaded successfully! The page will refresh to show updated data.")
        
        # Add a small delay and refresh
        import time
        time.sleep(2)
        st.rerun()
        
    except Exception as e:
        progress_bar.progress(0)
        status_text.text("")
        st.error(f"Upload failed: {e}")
        st.exception(e)
