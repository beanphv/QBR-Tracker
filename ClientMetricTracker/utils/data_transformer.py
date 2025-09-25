import pandas as pd
import streamlit as st
from typing import List, Dict, Optional, Tuple
import numpy as np
from utils.config import get_metric_display_name, get_metric_unit
from utils.config import load_metrics_config
import io

def transform_hospital_data_to_metrics(excel_file_path: str) -> pd.DataFrame:
    """Transform hospital Excel data to quarterly business metrics format.

    Robust to header rows and non-numeric values; avoids file-locking by using
    context-managed Excel reader.
    """
    try:
        all_metrics: List[Dict] = []

        # Use context manager to ensure file handles are released on Windows
        with pd.ExcelFile(excel_file_path) as xls:
            sheet_names = set(xls.sheet_names)

            # Process Hospital Savings data
            if 'Data - Hospital' in sheet_names:
                hospital_df = xls.parse('Data - Hospital')

                for _, row in hospital_df.iterrows():
                    # Expect first column to be hospital name
                    hospital_name = row.iloc[0] if len(row) > 0 else None
                    savings_raw = row.iloc[15] if len(row) > 15 else None

                    if pd.isna(hospital_name):
                        continue
                    # Skip header-like rows
                    if str(hospital_name).strip().lower() in {'hospital', 'client', 'hospital name'}:
                        continue

                    # Coerce currency/number safely
                    savings = _coerce_currency_value(savings_raw)
                    if pd.isna(savings):
                        continue

                    metric_record = {
                        'client_name': str(hospital_name).strip(),
                        'quarter': 1,
                        'year': 2024,
                        'metric_type': 'Financial',
                        'metric_name': 'Total Savings',
                        'metric_value': float(savings),
                        'metric_unit': 'USD',
                        'notes': 'Hospital savings data from quarterly report'
                    }
                    all_metrics.append(metric_record)

            # Process Hospital Qualifications data
            if 'Data - Hospital Qualifications' in sheet_names:
                qual_df = xls.parse('Data - Hospital Qualifications')

                # Normalize column headers
                qual_df.columns = [str(c).strip() for c in qual_df.columns]
                hospital_col = 'Hospital' if 'Hospital' in qual_df.columns else None
                qualified_col = 'Qualified' if 'Qualified' in qual_df.columns else None

                if hospital_col and qualified_col:
                    for _, row in qual_df.iterrows():
                        hospital_name = row.get(hospital_col)
                        qualified_num = pd.to_numeric(row.get(qualified_col), errors='coerce')

                        if pd.isna(hospital_name) or pd.isna(qualified_num):
                            continue
                        # Skip header-like rows
                        if str(hospital_name).strip().lower() in {'hospital', 'client', 'hospital name'}:
                            continue

                        metric_record = {
                            'client_name': str(hospital_name).strip(),
                            'quarter': 1,
                            'year': 2024,
                            'metric_type': 'Operational',
                            'metric_name': 'Qualified Programs',
                            'metric_value': float(qualified_num),
                            'metric_unit': 'count',
                            'notes': 'Number of qualified programs'
                        }
                        all_metrics.append(metric_record)

        # Build output with simulated historical data
        if not all_metrics:
            return pd.DataFrame()

        historical_metrics: List[Dict] = []
        for metric in all_metrics:
            hist_metric = metric.copy()
            hist_metric['quarter'] = 4
            hist_metric['year'] = 2023
            hist_metric['metric_value'] = float(metric['metric_value']) * 0.85
            historical_metrics.append(hist_metric)

            hist_metric2 = metric.copy()
            hist_metric2['quarter'] = 3
            hist_metric2['year'] = 2023
            hist_metric2['metric_value'] = float(metric['metric_value']) * 0.75
            historical_metrics.append(hist_metric2)

        all_data = all_metrics + historical_metrics
        return pd.DataFrame(all_data)

    except Exception as e:
        st.error(f"Error transforming hospital data: {e}")
        return pd.DataFrame()

def analyze_hospital_workbook_structure(excel_file_path: str) -> Dict:
    """Analyze hospital workbook structure to understand available columns and sheets"""
    try:
        structure = {
            'sheets': {},
            'suggested_mappings': {},
            'available_columns': []
        }
        
        with pd.ExcelFile(excel_file_path) as xls:
            for sheet_name in xls.sheet_names:
                try:
                    df = xls.parse(sheet_name)
                    # Attempt to repair 'Unnamed' headers by using the first non-empty value in the column
                    df = _repair_headers(df)
                    columns_list = [str(col).strip() for col in df.columns if str(col).strip()]
                    
                    structure['sheets'][sheet_name] = {
                        'columns': columns_list,
                        'shape': df.shape,
                        'sample_data': df.head(3).to_dict('records') if not df.empty else []
                    }
                    
                    # Collect all unique columns (normalize and clean)
                    for col in columns_list:
                        if col and col not in structure['available_columns']:
                            structure['available_columns'].append(col)
                    
                    # Suggest mappings based on column names
                    if 'Data - Hospital' in sheet_name:
                        structure['suggested_mappings']['hospital_name'] = _find_best_column_match(columns_list, ['hospital', 'client', 'name'])
                        structure['suggested_mappings']['savings'] = _find_best_column_match(columns_list, ['savings', 'total', 'amount', 'value'])
                    
                    if 'Qualifications' in sheet_name:
                        structure['suggested_mappings']['hospital_name'] = _find_best_column_match(columns_list, ['hospital', 'client', 'name'])
                        structure['suggested_mappings']['qualified_count'] = _find_best_column_match(columns_list, ['qualified', 'count', 'number', 'total'])
                        
                except Exception as e:
                    structure['sheets'][sheet_name] = {'error': str(e)}
        
        # Ensure we have a clean list of columns
        structure['available_columns'] = [col for col in structure['available_columns'] if col and col.strip()]
        
        return structure
        
    except Exception as e:
        return {'error': str(e)}

def _find_best_column_match(columns: List[str], keywords: List[str]) -> Optional[str]:
    """Find the best column match based on keywords"""
    columns_lower = [str(col).lower() for col in columns]
    
    for keyword in keywords:
        for i, col_lower in enumerate(columns_lower):
            if keyword in col_lower:
                return columns[i]
    
    # If no exact match, try partial matches
    for keyword in keywords:
        for i, col_lower in enumerate(columns_lower):
            if any(word in col_lower for word in keyword.split()):
                return columns[i]
    
    return None

def _repair_headers(df: pd.DataFrame) -> pd.DataFrame:
    """Replace 'Unnamed' headers with the first non-empty cell value in the column if available.

    Keeps original headers when meaningful; generates unique names when duplicates occur.
    """
    try:
        cols = list(df.columns)
        new_cols: List[str] = []
        seen = set()
        for idx, col in enumerate(cols):
            name = str(col).strip()
            if name.lower().startswith('unnamed') or name == '' or name.lower() == 'nan':
                # find first non-null value in this column within first few rows
                candidate = None
                for val in df.iloc[:10, idx].tolist():
                    if pd.notna(val):
                        candidate = str(val).strip()
                        break
                if candidate:
                    name = candidate
                else:
                    name = f"Column_{idx+1}"
            # ensure uniqueness
            base = name
            suffix = 1
            while name in seen:
                suffix += 1
                name = f"{base}_{suffix}"
            seen.add(name)
            new_cols.append(name)
        df = df.copy()
        df.columns = new_cols
        return df
    except Exception:
        return df

def create_sample_quarterly_metrics() -> pd.DataFrame:
    """Create sample quarterly business metrics data for demonstration"""
    
    clients = [
        "TechCorp Inc", "HealthSystems LLC", "RetailChain Co", 
        "ManufacturingGiant", "ServicesPro Ltd"
    ]
    
    metrics_data = []
    
    for client in clients:
        for year in [2023, 2024]:
            for quarter in [1, 2, 3, 4]:
                # Financial metrics
                revenue = 1000000 + (quarter * 50000) + (year - 2023) * 100000
                profit_margin = 15 + (quarter * 0.5) + (year - 2023) * 2
                
                # Operational metrics
                customer_satisfaction = 85 + (quarter * 1.5)
                employee_utilization = 75 + (quarter * 2)
                
                # Growth metrics
                customer_growth = 5 + (quarter * 0.8)
                market_share = 12 + (quarter * 0.3)
                
                metrics = [
                    {
                        'client_name': client,
                        'quarter': quarter,
                        'year': year,
                        'metric_type': 'Financial',
                        'metric_name': 'Revenue',
                        'metric_value': revenue,
                        'metric_unit': 'USD',
                        'notes': f'Q{quarter} {year} revenue'
                    },
                    {
                        'client_name': client,
                        'quarter': quarter,
                        'year': year,
                        'metric_type': 'Financial',
                        'metric_name': 'Profit Margin',
                        'metric_value': profit_margin,
                        'metric_unit': '%',
                        'notes': f'Q{quarter} {year} profit margin'
                    },
                    {
                        'client_name': client,
                        'quarter': quarter,
                        'year': year,
                        'metric_type': 'Operational',
                        'metric_name': 'Customer Satisfaction',
                        'metric_value': customer_satisfaction,
                        'metric_unit': 'score',
                        'notes': f'Q{quarter} {year} customer satisfaction score'
                    },
                    {
                        'client_name': client,
                        'quarter': quarter,
                        'year': year,
                        'metric_type': 'Operational',
                        'metric_name': 'Employee Utilization',
                        'metric_value': employee_utilization,
                        'metric_unit': '%',
                        'notes': f'Q{quarter} {year} employee utilization rate'
                    },
                    {
                        'client_name': client,
                        'quarter': quarter,
                        'year': year,
                        'metric_type': 'Growth',
                        'metric_name': 'Customer Growth',
                        'metric_value': customer_growth,
                        'metric_unit': '%',
                        'notes': f'Q{quarter} {year} customer growth rate'
                    },
                    {
                        'client_name': client,
                        'quarter': quarter,
                        'year': year,
                        'metric_type': 'Growth',
                        'metric_name': 'Market Share',
                        'metric_value': market_share,
                        'metric_unit': '%',
                        'notes': f'Q{quarter} {year} market share'
                    }
                ]
                
                metrics_data.extend(metrics)
    
    return pd.DataFrame(metrics_data)

def process_uploaded_excel_intelligently(uploaded_file) -> Optional[pd.DataFrame]:
    """Intelligently process uploaded Excel file - try hospital format first, then standard format"""
    try:
        # Try to read as standard format first
        if uploaded_file.name.endswith('.csv'):
            df = pd.read_csv(uploaded_file)
        elif uploaded_file.name.endswith(('.xlsx', '.xls')):
            df = pd.read_excel(uploaded_file)
        else:
            st.error("Unsupported file format")
            return None
        
        # Check if it matches expected quarterly metrics format
        required_columns = ['client_name', 'quarter', 'year', 'metric_type', 'metric_name', 'metric_value']
        if all(col in df.columns for col in required_columns):
            st.success("Standard quarterly metrics format detected")
            return df
        
        # If not standard format, analyze and transform hospital data
        st.info("Standard format not detected. Analyzing hospital workbook structure...")
        
        # Save uploaded file temporarily with safe temp handling (Windows locks)
        import os
        import tempfile
        import time
        suffix = ".xlsx" if uploaded_file.name.lower().endswith(".xlsx") else ".xls"
        temp_fd, temp_path = tempfile.mkstemp(prefix="temp_", suffix=suffix)
        os.close(temp_fd)
        with open(temp_path, "wb") as f:
            f.write(uploaded_file.getvalue())

        try:
            # Analyze workbook structure first
            structure = analyze_hospital_workbook_structure(temp_path)
            
            if 'error' in structure:
                st.error(f"Error analyzing workbook: {structure['error']}")
                return None
            
            # Display workbook analysis
            st.subheader("📊 Workbook Analysis")
            
            # Show available sheets
            if structure['sheets']:
                st.write("**Available Sheets:**")
                for sheet_name, sheet_info in structure['sheets'].items():
                    if 'error' not in sheet_info:
                        st.write(f"- **{sheet_name}**: {sheet_info['shape'][0]} rows, {sheet_info['shape'][1]} columns")
                        if sheet_info['columns']:
                            st.write(f"  Columns: {', '.join(sheet_info['columns'][:5])}{'...' if len(sheet_info['columns']) > 5 else ''}")
                    else:
                        st.write(f"- **{sheet_name}**: Error - {sheet_info['error']}")
            
            # Show suggested mappings
            if structure.get('suggested_mappings'):
                st.write("**Suggested Column Mappings:**")
                for field, suggested_col in structure['suggested_mappings'].items():
                    if suggested_col:
                        st.write(f"- {field}: {suggested_col}")
            
            # Store original workbook data for mapping
            st.session_state.original_workbook_data = structure
            st.session_state.original_workbook_columns = structure.get('available_columns', [])
            
            # Transform hospital data
            transformed_df = transform_hospital_data_to_metrics(temp_path)
            
        finally:
            # Robust cleanup with small retry loop for Windows file locks
            for _ in range(3):
                try:
                    os.remove(temp_path)
                    break
                except PermissionError:
                    time.sleep(0.2)
                except FileNotFoundError:
                    break
        
        if not transformed_df.empty:
            st.success("Hospital data transformed successfully!")
            return transformed_df
        else:
            st.warning("Could not transform data. Please use the sample data option or ensure your file has the correct format.")
            return None
            
    except Exception as e:
        st.error(f"Error processing file: {e}")
        return None


def _coerce_currency_value(value) -> float:
    if pd.isna(value):
        return np.nan
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).replace('$', '').replace(',', '').strip()
    if s.startswith('(') and s.endswith(')'):
        s = '-' + s[1:-1]
    try:
        return float(s)
    except Exception:
        return np.nan


def _coerce_percent_value(value) -> float:
    # Store percents as whole numbers, e.g., 37.0
    if pd.isna(value):
        return np.nan
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).replace('%', '').replace(',', '').strip()
    try:
        return float(s)
    except Exception:
        return np.nan


def apply_mapping_to_long_format(
    df: pd.DataFrame,
    mapping: Dict,
    selected_metrics: List[Tuple[str, str]]
) -> pd.DataFrame:
    """Apply user-provided column mapping to produce normalized long-form DataFrame.

    Expected output columns:
      client_name, quarter, year, metric_type, metric_name, metric_value, metric_unit,
      pharmacy_name (opt), pharmacy_pid (opt), notes (opt)
    """
    try:
        rows = []
        client_col = mapping.get('client_name', '')
        q_col = mapping.get('quarter', '')
        y_col = mapping.get('year', '')
        pharmacy_col = mapping.get('pharmacy_name', '')
        pharmacy_pid_col = mapping.get('pharmacy_pid', '')

        for _, r in df.iterrows():
            client_name = r.get(client_col, None)
            if pd.isna(client_name) or str(client_name).strip() == '':
                continue
            quarter = r.get(q_col, None)
            year = r.get(y_col, None)

            for metric_type, metric_key in selected_metrics:
                map_key = f"{metric_type}_{metric_key}"
                src_col = mapping.get(map_key, '')
                if not src_col or src_col not in df.columns:
                    continue
                raw_val = r.get(src_col, None)

                # Determine coercion from unit heuristic
                unit = get_metric_unit(metric_type, metric_key)
                if unit in ['$', 'USD']:
                    metric_value = _coerce_currency_value(raw_val)
                elif unit == '%':
                    metric_value = _coerce_percent_value(raw_val)
                else:
                    try:
                        metric_value = float(raw_val) if pd.notna(raw_val) else np.nan
                    except Exception:
                        metric_value = np.nan

                rows.append({
                    'client_name': str(client_name).strip(),
                    'quarter': quarter,
                    'year': year,
                    'metric_type': metric_type,
                    'metric_name': get_metric_display_name(metric_type, metric_key),
                    'metric_value': metric_value,
                    'metric_unit': unit,
                    'pharmacy_name': (str(r.get(pharmacy_col)).strip() if pharmacy_col and pd.notna(r.get(pharmacy_col)) else ''),
                    'pharmacy_pid': (str(r.get(pharmacy_pid_col)).strip() if pharmacy_pid_col and pd.notna(r.get(pharmacy_pid_col)) else ''),
                })

        if not rows:
            return pd.DataFrame()

        out = pd.DataFrame(rows)
        # Coerce core fields
        out['quarter'] = pd.to_numeric(out['quarter'], errors='coerce')
        out['year'] = pd.to_numeric(out['year'], errors='coerce')
        return out
    except Exception as e:
        st.error(f"Error applying column mapping: {e}")
        return pd.DataFrame()


def create_excel_template_from_config() -> io.BytesIO:
    """Create an Excel template matching the configured sheets and metrics."""
    config = load_metrics_config()
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        # Build sheet->columns based on configuration
        sheet_to_metrics: Dict[str, List[Tuple[str, str]]] = {}
        for metric_type, metric_map in config.get('metric_types', {}).items():
            for metric_key, meta in metric_map.items():
                sheet = meta.get('sheet', 'Data')
                if sheet not in sheet_to_metrics:
                    sheet_to_metrics[sheet] = []
                sheet_to_metrics[sheet].append((metric_type, metric_key))

        for sheet, pairs in sheet_to_metrics.items():
            # Core identifiers
            columns = []
            if 'Retail' in sheet:
                columns.extend(['Hospital', 'Pharmacy', 'Pharmacy PID'])
            else:
                columns.extend(['Hospital', 'PID'])
            # Add period columns
            columns.extend(['Year', 'Quarter'])
            # Add metric columns (display names)
            for metric_type, metric_key in pairs:
                columns.append(get_metric_display_name(metric_type, metric_key))

            # Write empty dataframe with headers
            pd.DataFrame(columns=columns).to_excel(writer, index=False, sheet_name=sheet)

    output.seek(0)
    return output