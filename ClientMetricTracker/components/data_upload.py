import streamlit as st
import pandas as pd
from typing import Dict, List, Tuple
from database import get_all_clients, insert_client, insert_metrics, get_client_metrics
from utils.data_processing import (
    process_uploaded_file, 
    validate_metrics_data, 
    standardize_metrics_data,
    prepare_metrics_for_database
)
from utils.data_transformer import (
    process_uploaded_excel_intelligently,
    create_sample_quarterly_metrics,
    apply_mapping_to_long_format,
    create_excel_template_from_config
)
from utils.config import (
    load_metrics_config, 
    get_all_metric_keys, 
    get_metric_display_name,
    get_metrics_by_sheet,
    get_metric_sheet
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

    # Template download
    with st.expander("📥 Download Excel Template", expanded=False):
        if st.button("Generate Template", key="generate_template"):
            buf = create_excel_template_from_config()
            # Use a unique filename each time to avoid OS/app caching mishaps
            from datetime import datetime
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            st.download_button(
                label="Download Template (.xlsx)",
                data=buf,
                file_name=f"qbr_template_{ts}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                key=f"download_template_btn_{ts}"
            )
    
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
        
        # Select target metrics from config
        st.subheader("3. Select Target Metrics")
        try:
            metrics_config = load_metrics_config()
            metric_pairs = get_all_metric_keys()
            # Build human-friendly labels
            option_labels = [
                f"{mtype}: {mname} (" + get_metric_display_name(mtype, mname) + ")"
                for (mtype, mname) in metric_pairs
            ]
            # Default: select all
            default_indices = list(range(len(metric_pairs)))
            selected_labels = st.multiselect(
                "Choose metrics to import",
                options=option_labels,
                default=[option_labels[i] for i in default_indices] if option_labels else [],
                help="These are defined in metrics_config.json"
            )
            # Map labels back to (metric_type, metric_name)
            label_to_pair = {label: pair for label, pair in zip(option_labels, metric_pairs)}
            st.session_state.selected_metrics = [label_to_pair[l] for l in selected_labels]
        except Exception as e:
            st.warning(f"Could not load metrics config: {e}")

        # Column mapping UI
        st.subheader("4. Column Mapping")
        if 'selected_metrics' in st.session_state and st.session_state.selected_metrics:
            render_column_mapping_ui(df, st.session_state.selected_metrics)
        else:
            st.warning("Please select metrics first to proceed with column mapping.")

        # Data validation
        st.subheader("5. Data Validation")
        
        # If we have a mapping and selected metrics, apply it first
        mapped_df = df
        if 'column_mapping' in st.session_state and 'selected_metrics' in st.session_state and st.session_state.selected_metrics:
            with st.spinner("Applying column mapping..."):
                mapped_df = apply_mapping_to_long_format(df, st.session_state.column_mapping, st.session_state.selected_metrics)
                if mapped_df is None or mapped_df.empty:
                    st.error("Column mapping produced no data. Please adjust your selections.")
                    return

        with st.spinner("Validating data..."):
            is_valid, validation_errors = validate_metrics_data(mapped_df)
        
        if is_valid:
            st.success("✅ Data validation passed!")
            
            # Standardize data
            with st.spinner("Standardizing data..."):
                standardized_df = standardize_metrics_data(mapped_df)
            
            # Show data summary
            st.subheader("6. Data Summary")
            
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
                st.subheader("7. Upload Options")
                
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


def render_column_mapping_ui(df: pd.DataFrame, selected_metrics: List[Tuple[str, str]]):
    """Render the column mapping interface for Excel files"""
    
    # Get available columns from the original workbook if available, otherwise from dataframe
    if hasattr(st.session_state, 'original_workbook_columns') and st.session_state.original_workbook_columns:
        available_columns = st.session_state.original_workbook_columns
        st.info(f"Using original workbook columns for mapping ({len(available_columns)} columns found)")
    else:
        available_columns = list(df.columns)
        st.warning(f"Using transformed data columns - original workbook analysis not available ({len(available_columns)} columns found)")
    
    # Debug information
    with st.expander("🔍 Debug Information", expanded=False):
        st.write(f"**Available columns ({len(available_columns)}):**")
        st.write(available_columns[:10])  # Show first 10 columns
        if len(available_columns) > 10:
            st.write(f"... and {len(available_columns) - 10} more columns")
        
        if hasattr(st.session_state, 'original_workbook_data'):
            st.write("**Original workbook data available:** ✅")
        else:
            st.write("**Original workbook data available:** ❌")
    
    # Required core fields
    core_fields = {
        'client_name': 'Client Name (Hospital)',
        'quarter': 'Quarter (1-4)',
        'year': 'Year (e.g., 2024)'
    }
    
    st.write("**Map Excel columns to required fields:**")
    
    # Create mapping for core fields with intelligent suggestions
    mapping = {}
    core_col1, core_col2, core_col3 = st.columns(3)
    
    # Find best matches for core fields
    hospital_suggestions = _find_column_suggestions(available_columns, ['hospital', 'client', 'name', 'facility'])
    quarter_suggestions = _find_column_suggestions(available_columns, ['quarter', 'q', 'period'])
    year_suggestions = _find_column_suggestions(available_columns, ['year', 'date', 'time'])
    
    with core_col1:
        # Pre-select the best match for hospital name
        default_hospital = 0
        if hospital_suggestions:
            try:
                default_hospital = available_columns.index(hospital_suggestions[0]) + 1
            except ValueError:
                pass
                
        mapping['client_name'] = st.selectbox(
            "Hospital",
            options=[''] + available_columns,
            index=default_hospital,
            help="Column containing hospital names"
        )
    
    with core_col2:
        # Pre-select the best match for quarter
        default_quarter = 0
        if quarter_suggestions:
            try:
                default_quarter = available_columns.index(quarter_suggestions[0]) + 1
            except ValueError:
                pass
                
        mapping['quarter'] = st.selectbox(
            "Quarter",
            options=[''] + available_columns,
            index=default_quarter,
            help="Column containing quarter numbers (1-4)"
        )
    
    with core_col3:
        # Pre-select the best match for year
        default_year = 0
        if year_suggestions:
            try:
                default_year = available_columns.index(year_suggestions[0]) + 1
            except ValueError:
                pass
                
        mapping['year'] = st.selectbox(
            "Year",
            options=[''] + available_columns,
            index=default_year,
            help="Column containing year values"
        )
    
    # Optional identifiers
    id_col1, id_col2 = st.columns(2)
    with id_col1:
        mapping['hospital_pid'] = st.selectbox(
            "Hospital PID (optional)",
            options=[''] + available_columns,
            index=0
        )
    with id_col2:
        mapping['pharmacy_name'] = st.selectbox(
            "Pharmacy (optional)",
            options=[''] + available_columns,
            index=0
        )
    id_col3 = st.columns(1)[0]
    with id_col3:
        mapping['pharmacy_pid'] = st.selectbox(
            "Pharmacy PID (optional)",
            options=[''] + available_columns,
            index=0
        )

    # Check if all core fields are mapped
    core_mapped = all(mapping[field] for field in core_fields.keys())
    
    if not core_mapped:
        st.warning("⚠️ Please map all required core fields (Client Name, Quarter, Year)")
        return
    
    st.markdown("---")
    st.write("**Map Excel columns to selected metrics:**")
    
    # Group metrics by sheet for better organization
    sheet_metrics = {}
    for metric_type, metric_name in selected_metrics:
        sheet = get_metric_sheet(metric_type, metric_name)
        if sheet not in sheet_metrics:
            sheet_metrics[sheet] = []
        sheet_metrics[sheet].append((metric_type, metric_name))
    
    # Render mapping for each sheet
    for sheet_name, metrics in sheet_metrics.items():
        if sheet_name:  # Only show if sheet is specified
            st.write(f"**{sheet_name}:**")
        
        # Create columns for metric mapping
        cols_per_row = 2
        for i in range(0, len(metrics), cols_per_row):
            cols = st.columns(cols_per_row)
            
            for j, (metric_type, metric_name) in enumerate(metrics[i:i+cols_per_row]):
                with cols[j]:
                    display_name = get_metric_display_name(metric_type, metric_name)
                    mapping[f"{metric_type}_{metric_name}"] = st.selectbox(
                        display_name,
                        options=[''] + available_columns,
                        index=0,
                        help=f"Map to {display_name} column",
                        key=f"map_{metric_type}_{metric_name}"
                    )
    
    # Store mapping in session state
    st.session_state.column_mapping = mapping
    
    # Show mapping summary
    mapped_metrics = [k for k, v in mapping.items() if k not in core_fields and v]
    st.success(f"✅ Mapped {len(mapped_metrics)} metrics to Excel columns")
    
    # Show preview of mapped data
    if st.button("Preview Mapped Data", key="preview_mapped"):
        preview_mapped_data(df, mapping, selected_metrics)


def _find_column_suggestions(columns: List[str], keywords: List[str]) -> List[str]:
    """Find columns that match the given keywords"""
    suggestions = []
    columns_lower = [str(col).lower() for col in columns]
    
    for keyword in keywords:
        for i, col_lower in enumerate(columns_lower):
            if keyword in col_lower and columns[i] not in suggestions:
                suggestions.append(columns[i])
    
    return suggestions

def preview_mapped_data(df: pd.DataFrame, mapping: Dict, selected_metrics: List[Tuple[str, str]]):
    """Preview how the mapped data will look"""
    
    try:
        # Create a preview dataframe with mapped columns
        preview_data = []
        
        for _, row in df.iterrows():
            # Get core field values
            client_name = row.get(mapping.get('client_name', ''), '')
            quarter = row.get(mapping.get('quarter', ''), '')
            year = row.get(mapping.get('year', ''), '')
            
            # Get metric values
            for metric_type, metric_name in selected_metrics:
                metric_key = f"{metric_type}_{metric_name}"
                column_name = mapping.get(metric_key, '')
                
                if column_name and column_name in df.columns:
                    metric_value = row.get(column_name, '')
                    
                    preview_data.append({
                        'client_name': client_name,
                        'quarter': quarter,
                        'year': year,
                        'metric_type': metric_type,
                        'metric_name': get_metric_display_name(metric_type, metric_name),
                        'metric_value': metric_value
                    })
        
        if preview_data:
            preview_df = pd.DataFrame(preview_data)
            st.write("**Preview of mapped data (first 10 rows):**")
            st.dataframe(preview_df.head(10), use_container_width=True)
        else:
            st.warning("No data could be mapped with current column selections")
            
    except Exception as e:
        st.error(f"Error previewing mapped data: {e}")
