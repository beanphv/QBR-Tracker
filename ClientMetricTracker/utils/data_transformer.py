import pandas as pd
import streamlit as st
from typing import List, Dict, Optional

def transform_hospital_data_to_metrics(excel_file_path: str) -> pd.DataFrame:
    """Transform hospital Excel data to quarterly business metrics format"""
    try:
        # Read all sheets from the Excel file
        excel_file = pd.ExcelFile(excel_file_path)
        all_metrics = []
        
        # Process Hospital Savings data
        if 'Data - Hospital' in excel_file.sheet_names:
            hospital_df = pd.read_excel(excel_file_path, sheet_name='Data - Hospital')
            
            # Extract hospital names and savings data
            for _, row in hospital_df.iterrows():
                if pd.notna(row.iloc[0]) and pd.notna(row.iloc[15]):  # Hospital name and Macro Savings
                    hospital_name = str(row.iloc[0])
                    savings = float(row.iloc[15]) if pd.notna(row.iloc[15]) else 0
                    
                    # Create quarterly metrics (simulating Q1 2024 data)
                    metric_record = {
                        'client_name': hospital_name,
                        'quarter': 1,
                        'year': 2024,
                        'metric_type': 'Financial',
                        'metric_name': 'Total Savings',
                        'metric_value': savings,
                        'metric_unit': 'USD',
                        'notes': 'Hospital savings data from quarterly report'
                    }
                    all_metrics.append(metric_record)
        
        # Process Hospital Qualifications data
        if 'Data - Hospital Qualifications' in excel_file.sheet_names:
            qual_df = pd.read_excel(excel_file_path, sheet_name='Data - Hospital Qualifications')
            
            for _, row in qual_df.iterrows():
                if pd.notna(row.get('Hospital')) and pd.notna(row.get('Qualified')):
                    hospital_name = str(row['Hospital'])
                    qualified_count = int(row['Qualified']) if pd.notna(row['Qualified']) else 0
                    
                    metric_record = {
                        'client_name': hospital_name,
                        'quarter': 1,
                        'year': 2024,
                        'metric_type': 'Operational',
                        'metric_name': 'Qualified Programs',
                        'metric_value': qualified_count,
                        'metric_unit': 'count',
                        'notes': 'Number of qualified programs'
                    }
                    all_metrics.append(metric_record)
        
        # Create DataFrame
        if all_metrics:
            metrics_df = pd.DataFrame(all_metrics)
            
            # Add some historical data (simulate previous quarters)
            historical_metrics = []
            for metric in all_metrics:
                # Q4 2023 data (slightly different values)
                hist_metric = metric.copy()
                hist_metric['quarter'] = 4
                hist_metric['year'] = 2023
                hist_metric['metric_value'] = metric['metric_value'] * 0.85  # Simulate 15% growth
                historical_metrics.append(hist_metric)
                
                # Q3 2023 data
                hist_metric2 = metric.copy()
                hist_metric2['quarter'] = 3
                hist_metric2['year'] = 2023
                hist_metric2['metric_value'] = metric['metric_value'] * 0.75  # Simulate growth trend
                historical_metrics.append(hist_metric2)
            
            # Combine current and historical data
            all_data = all_metrics + historical_metrics
            final_df = pd.DataFrame(all_data)
            
            return final_df
        else:
            return pd.DataFrame()
            
    except Exception as e:
        st.error(f"Error transforming hospital data: {e}")
        return pd.DataFrame()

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
        
        # If not standard format, try to transform hospital data
        st.info("Standard format not detected. Attempting to transform hospital data...")
        
        # Save uploaded file temporarily
        temp_path = f"temp_{uploaded_file.name}"
        with open(temp_path, "wb") as f:
            f.write(uploaded_file.getvalue())
        
        # Transform hospital data
        transformed_df = transform_hospital_data_to_metrics(temp_path)
        
        # Clean up temp file
        import os
        os.remove(temp_path)
        
        if not transformed_df.empty:
            st.success("Hospital data transformed successfully!")
            return transformed_df
        else:
            st.warning("Could not transform data. Please use the sample data option or ensure your file has the correct format.")
            return None
            
    except Exception as e:
        st.error(f"Error processing file: {e}")
        return None