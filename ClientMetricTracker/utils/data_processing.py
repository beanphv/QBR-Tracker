import pandas as pd
import numpy as np
import streamlit as st
from typing import Dict, List, Optional, Tuple
import re
from utils.config import get_metric_unit
import io

def process_uploaded_file(uploaded_file) -> Optional[pd.DataFrame]:
    """Process uploaded CSV or Excel file and return DataFrame"""
    try:
        if uploaded_file.name.endswith('.csv'):
            df = pd.read_csv(uploaded_file)
        elif uploaded_file.name.endswith(('.xlsx', '.xls')):
            # For Excel files, read all sheets and combine them
            excel_file = pd.ExcelFile(uploaded_file)
            dfs = []
            
            for sheet_name in excel_file.sheet_names:
                sheet_df = pd.read_excel(uploaded_file, sheet_name=sheet_name)
                sheet_df['source_sheet'] = sheet_name
                dfs.append(sheet_df)
            
            if dfs:
                df = pd.concat(dfs, ignore_index=True)
            else:
                st.error("No data found in Excel file")
                return None
        else:
            st.error("Unsupported file format. Please upload CSV or Excel files.")
            return None
        
        return df
        
    except Exception as e:
        st.error(f"Error processing file: {e}")
        return None

def validate_metrics_data(df: pd.DataFrame) -> Tuple[bool, List[str]]:
    """Validate uploaded metrics data and return validation status and errors"""
    errors = []
    
    # Required columns
    required_columns = ['client_name', 'quarter', 'year', 'metric_type', 'metric_name', 'metric_value']
    
    # Check for required columns
    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        errors.append(f"Missing required columns: {', '.join(missing_columns)}")
    
    if not errors:  # Only proceed if we have required columns
        # Check for empty values in required columns
        for col in required_columns:
            if df[col].isnull().any():
                errors.append(f"Column '{col}' contains empty values")
        
        # Validate data types and ranges
        if not pd.api.types.is_numeric_dtype(df['quarter']):
            try:
                df['quarter'] = pd.to_numeric(df['quarter'])
            except:
                errors.append("Quarter column must contain numeric values")
        else:
            quarter_check = df['quarter'].between(1, 4)
            if not quarter_check.all():
                errors.append("Quarter values must be between 1 and 4")
        
        if not pd.api.types.is_numeric_dtype(df['year']):
            try:
                df['year'] = pd.to_numeric(df['year'])
            except:
                errors.append("Year column must contain numeric values")
        else:
            current_year = pd.Timestamp.now().year
            if not df['year'].between(2000, current_year + 5).all():
                errors.append(f"Year values must be between 2000 and {current_year + 5}")
        
        if not pd.api.types.is_numeric_dtype(df['metric_value']):
            try:
                df['metric_value'] = pd.to_numeric(df['metric_value'], errors='coerce')
                if df['metric_value'].isnull().any():
                    errors.append("Some metric values could not be converted to numbers")
            except:
                errors.append("Metric value column must contain numeric values")
    
    return len(errors) == 0, errors

def _coerce_currency(val):
    if pd.isna(val):
        return np.nan
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val)
    s = s.replace(',', '').replace('$', '').strip()
    # parentheses denote negative
    if s.startswith('(') and s.endswith(')'):
        s = '-' + s[1:-1]
    try:
        return float(s)
    except Exception:
        return np.nan


def _coerce_percent(val):
    if pd.isna(val):
        return np.nan
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip()
    s = s.replace('%', '').replace(',', '')
    try:
        return float(s)
    except Exception:
        return np.nan


def standardize_metrics_data(df: pd.DataFrame) -> pd.DataFrame:
    """Standardize and clean metrics data"""
    try:
        # Create a copy to avoid modifying original
        clean_df = df.copy()
        
        # Standardize column names
        clean_df.columns = clean_df.columns.str.lower().str.strip()
        
        # Clean string columns
        string_columns = ['client_name', 'metric_type', 'metric_name', 'metric_unit']
        for col in string_columns:
            if col in clean_df.columns:
                clean_df[col] = clean_df[col].astype(str).str.strip()
        
        # Ensure numeric columns are properly typed
        numeric_columns = ['quarter', 'year', 'metric_value']
        for col in numeric_columns:
            if col in clean_df.columns:
                clean_df[col] = pd.to_numeric(clean_df[col], errors='coerce')
        
        # Remove rows with critical missing values
        clean_df = clean_df.dropna(subset=['client_name', 'quarter', 'year', 'metric_type', 'metric_name', 'metric_value'])
        
        # Add missing optional columns with defaults
        if 'metric_unit' not in clean_df.columns:
            clean_df['metric_unit'] = ''
        if 'notes' not in clean_df.columns:
            clean_df['notes'] = ''
        
        return clean_df
        
    except Exception as e:
        st.error(f"Error standardizing data: {e}")
        return df

def calculate_qoq_change(df: pd.DataFrame, metric_name: str, client_name: Optional[str] = None) -> pd.DataFrame:
    """Calculate quarter-over-quarter change for a specific metric"""
    try:
        # Filter data
        filtered_df = df[df['metric_name'] == metric_name].copy()
        
        if client_name:
            filtered_df = filtered_df[filtered_df['client_name'] == client_name]
        
        if filtered_df.empty:
            return pd.DataFrame()
        
        # Create period column for sorting
        filtered_df['period'] = filtered_df['year'] * 100 + filtered_df['quarter']
        filtered_df = filtered_df.sort_values(['client_name', 'period'])
        
        # Calculate QoQ change
        result_data = []
        
        for client in filtered_df['client_name'].unique():
            client_data = filtered_df[filtered_df['client_name'] == client].copy()
            client_data = client_data.sort_values('period')
            
            for i in range(1, len(client_data)):
                current = client_data.iloc[i]
                previous = client_data.iloc[i-1]
                
                if pd.notna(current['metric_value']) and pd.notna(previous['metric_value']) and previous['metric_value'] != 0:
                    qoq_change = ((current['metric_value'] - previous['metric_value']) / previous['metric_value']) * 100
                else:
                    qoq_change = np.nan
                
                result_data.append({
                    'client_name': current['client_name'],
                    'quarter': current['quarter'],
                    'year': current['year'],
                    'metric_name': metric_name,
                    'current_value': current['metric_value'],
                    'previous_value': previous['metric_value'],
                    'qoq_change_percent': qoq_change,
                    'period': current['period']
                })
        
        return pd.DataFrame(result_data)
        
    except Exception as e:
        st.error(f"Error calculating QoQ change: {e}")
        return pd.DataFrame()

def export_to_csv(df: pd.DataFrame, filename: str = "client_metrics_export.csv") -> io.StringIO:
    """Export DataFrame to CSV format for download"""
    try:
        output = io.StringIO()
        df.to_csv(output, index=False)
        output.seek(0)
        return output
    except Exception as e:
        st.error(f"Error exporting to CSV: {e}")
        return None

def get_summary_statistics(df: pd.DataFrame, group_by: List[str] = None) -> pd.DataFrame:
    """Get summary statistics for metrics data"""
    try:
        if df.empty:
            return pd.DataFrame()
        
        if group_by is None:
            group_by = ['metric_type', 'metric_name']
        
        # Filter numeric columns
        numeric_df = df.select_dtypes(include=[np.number])
        
        if 'metric_value' not in numeric_df.columns:
            return pd.DataFrame()
        
        # Group and calculate statistics
        summary = df.groupby(group_by)['metric_value'].agg([
            'count',
            'mean',
            'median',
            'std',
            'min',
            'max'
        ]).round(2)
        
        summary = summary.reset_index()
        summary.columns = group_by + ['Count', 'Mean', 'Median', 'Std Dev', 'Min', 'Max']
        
        return summary
        
    except Exception as e:
        st.error(f"Error calculating summary statistics: {e}")
        return pd.DataFrame()

def prepare_metrics_for_database(df: pd.DataFrame, client_mapping: Dict[str, int]) -> List[Dict]:
    """Prepare metrics data for database insertion"""
    try:
        metrics_data = []
        
        for _, row in df.iterrows():
            client_name = row['client_name']
            
            if client_name not in client_mapping:
                st.warning(f"Client '{client_name}' not found in mapping. Skipping.")
                continue
            
            metric_record = {
                'client_id': client_mapping[client_name],
                'quarter': int(row['quarter']),
                'year': int(row['year']),
                'metric_type': str(row['metric_type']),
                'metric_name': str(row['metric_name']),
                'metric_value': float(row['metric_value']) if pd.notna(row['metric_value']) else None,
                'metric_unit': str(row.get('metric_unit', '')),
                'notes': str(row.get('notes', ''))
            }
            # Optional hospital/retail identifiers
            if 'pharmacy_name' in row and pd.notna(row['pharmacy_name']) and str(row['pharmacy_name']).strip():
                metric_record['pharmacy_name'] = str(row['pharmacy_name']).strip()
            if 'pharmacy_pid' in row and pd.notna(row['pharmacy_pid']) and str(row['pharmacy_pid']).strip():
                metric_record['pharmacy_pid'] = str(row['pharmacy_pid']).strip()
            
            metrics_data.append(metric_record)
        
        return metrics_data
        
    except Exception as e:
        st.error(f"Error preparing metrics for database: {e}")
        return []

def filter_dataframe(df: pd.DataFrame, filters: Dict) -> pd.DataFrame:
    """Apply filters to DataFrame based on provided filter dictionary"""
    try:
        filtered_df = df.copy()
        
        for column, value in filters.items():
            if value and column in filtered_df.columns:
                if isinstance(value, list):
                    filtered_df = filtered_df[filtered_df[column].isin(value)]
                else:
                    filtered_df = filtered_df[filtered_df[column] == value]
        
        return filtered_df
        
    except Exception as e:
        st.error(f"Error filtering DataFrame: {e}")
        return df
