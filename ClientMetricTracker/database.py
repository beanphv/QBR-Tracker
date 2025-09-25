import sqlite3
import pandas as pd
import streamlit as st
import os
from datetime import datetime
from typing import List, Dict, Optional, Tuple

def get_db_connection():
    """Get database connection using SQLite"""
    try:
        # Create database file in the project directory
        db_path = os.path.join(os.path.dirname(__file__), "client_metrics.db")
        conn = sqlite3.connect(db_path)
        # Enable foreign key constraints
        conn.execute("PRAGMA foreign_keys = ON")
        return conn
    except Exception as e:
        st.error(f"Database connection failed: {e}")
        raise

def init_database():
    """Initialize database tables"""
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Create clients table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS clients (
                client_id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_name TEXT UNIQUE NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Create retail locations table (Option B normalization)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS retail_locations (
                location_id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_id INTEGER REFERENCES clients(client_id) ON DELETE CASCADE,
                pharmacy_name TEXT NOT NULL,
                pharmacy_pid TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(client_id, pharmacy_pid)
            )
        """)

        # Create metrics table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS client_metrics (
                metric_id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_id INTEGER REFERENCES clients(client_id) ON DELETE CASCADE,
                location_id INTEGER REFERENCES retail_locations(location_id),
                quarter INTEGER NOT NULL,
                year INTEGER NOT NULL,
                metric_type TEXT NOT NULL,
                metric_name TEXT NOT NULL,
                metric_value REAL,
                metric_unit TEXT,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(client_id, location_id, quarter, year, metric_type, metric_name)
            )
        """)

        # Ensure location_id column exists if table was created previously without it
        # SQLite doesn't support IF NOT EXISTS for ALTER TABLE ADD COLUMN
        # This is handled by the table creation above
        
        # Create audit log table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS audit_log (
                log_id INTEGER PRIMARY KEY AUTOINCREMENT,
                table_name TEXT NOT NULL,
                operation TEXT NOT NULL,
                record_id INTEGER,
                old_values TEXT,
                new_values TEXT,
                user_info TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Create indexes for better performance
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_client_metrics_client_id 
            ON client_metrics(client_id)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_client_metrics_location_id 
            ON client_metrics(location_id)
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_client_metrics_quarter_year 
            ON client_metrics(quarter, year)
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_client_metrics_type 
            ON client_metrics(metric_type)
        """)
        
        conn.commit()
        
    except Exception as e:
        if conn:
            conn.rollback()
        raise e
    finally:
        if conn:
            conn.close()

def _get_or_create_retail_location(cursor, client_id: int, pharmacy_name: str, pharmacy_pid: str) -> int:
    """Get or create a retail location and return its location_id."""
    cursor.execute(
        """
        SELECT location_id FROM retail_locations
        WHERE client_id = %s AND ((pharmacy_pid IS NOT NULL AND pharmacy_pid = %s) OR (pharmacy_pid IS NULL AND pharmacy_name = %s))
        """,
        (client_id, pharmacy_pid if pharmacy_pid else None, pharmacy_name)
    )
    row = cursor.fetchone()
    if row:
        return row[0]
    cursor.execute(
        """
        INSERT INTO retail_locations (client_id, pharmacy_name, pharmacy_pid)
        VALUES (%s, %s, %s)
        RETURNING location_id
        """,
        (client_id, pharmacy_name, pharmacy_pid)
    )
    return cursor.fetchone()[0]

def get_all_clients() -> List[Dict]:
    """Get all clients from database"""
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT client_id, client_name, created_at, updated_at 
            FROM clients 
            ORDER BY client_name
        """)
        
        columns = [desc[0] for desc in cursor.description]
        results = cursor.fetchall()
        
        return [dict(zip(columns, row)) for row in results]
        
    except Exception as e:
        st.error(f"Error fetching clients: {e}")
        return []
    finally:
        if conn:
            conn.close()

def get_client_metrics(client_id: Optional[int] = None, 
                      quarter: Optional[int] = None, 
                      year: Optional[int] = None,
                      metric_type: Optional[str] = None) -> pd.DataFrame:
    """Get client metrics with optional filters"""
    conn = None
    try:
        conn = get_db_connection()
        
        query = """
            SELECT 
                cm.metric_id,
                c.client_name,
                c.client_id,
                cm.quarter,
                cm.year,
                cm.metric_type,
                cm.metric_name,
                cm.metric_value,
                cm.metric_unit,
                cm.notes,
                cm.created_at,
                cm.updated_at
            FROM client_metrics cm
            JOIN clients c ON cm.client_id = c.client_id
            WHERE 1=1
        """
        
        params = []
        
        if client_id:
            query += " AND cm.client_id = %s"
            params.append(client_id)
        
        if quarter:
            query += " AND cm.quarter = %s"
            params.append(quarter)
            
        if year:
            query += " AND cm.year = %s"
            params.append(year)
            
        if metric_type:
            query += " AND cm.metric_type = %s"
            params.append(metric_type)
        
        query += " ORDER BY c.client_name, cm.year DESC, cm.quarter DESC, cm.metric_type, cm.metric_name"
        
        df = pd.read_sql_query(query, conn, params=params)
        return df
        
    except Exception as e:
        st.error(f"Error fetching metrics: {e}")
        return pd.DataFrame()
    finally:
        if conn:
            conn.close()

def insert_client(client_name: str) -> int:
    """Insert a new client and return client_id"""
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO clients (client_name) 
            VALUES (%s) 
            ON CONFLICT (client_name) DO UPDATE SET 
                updated_at = CURRENT_TIMESTAMP
            RETURNING client_id
        """, (client_name,))
        
        result = cursor.fetchone()
        if result:
            client_id = result[0]
        else:
            raise Exception("Failed to insert client")
        conn.commit()
        return client_id
        
    except Exception as e:
        if conn:
            conn.rollback()
        st.error(f"Error inserting client: {e}")
        raise
    finally:
        if conn:
            conn.close()

def insert_metrics(metrics_data: List[Dict]) -> bool:
    """Insert multiple metrics records"""
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        for metric in metrics_data:
            location_id = None
            # If retail-specific info present, resolve location_id
            pharmacy_name = metric.get('pharmacy_name')
            pharmacy_pid = metric.get('pharmacy_pid')
            if pharmacy_name or pharmacy_pid:
                location_id = _get_or_create_retail_location(cursor, metric['client_id'], pharmacy_name or '', pharmacy_pid or '')

            cursor.execute("""
                INSERT INTO client_metrics 
                (client_id, location_id, quarter, year, metric_type, metric_name, metric_value, metric_unit, notes)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (client_id, location_id, quarter, year, metric_type, metric_name) 
                DO UPDATE SET 
                    metric_value = EXCLUDED.metric_value,
                    metric_unit = EXCLUDED.metric_unit,
                    notes = EXCLUDED.notes,
                    updated_at = CURRENT_TIMESTAMP
            """, (
                metric['client_id'],
                location_id,
                metric['quarter'],
                metric['year'],
                metric['metric_type'],
                metric['metric_name'],
                metric['metric_value'],
                metric.get('metric_unit', ''),
                metric.get('notes', '')
            ))
        
        conn.commit()
        return True
        
    except Exception as e:
        if conn:
            conn.rollback()
        st.error(f"Error inserting metrics: {e}")
        return False
    finally:
        if conn:
            conn.close()

def get_available_quarters_years() -> Tuple[List[int], List[int]]:
    """Get available quarters and years from metrics data"""
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT DISTINCT quarter, year 
            FROM client_metrics 
            ORDER BY year DESC, quarter DESC
        """)
        
        results = cursor.fetchall()
        quarters = sorted(list(set([r[0] for r in results])))
        years = sorted(list(set([r[1] for r in results])), reverse=True)
        
        return quarters, years
        
    except Exception as e:
        st.error(f"Error fetching quarters/years: {e}")
        return [], []
    finally:
        if conn:
            conn.close()

def get_metric_types() -> List[str]:
    """Get all available metric types"""
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT DISTINCT metric_type 
            FROM client_metrics 
            ORDER BY metric_type
        """)
        
        results = cursor.fetchall()
        return [r[0] for r in results]
        
    except Exception as e:
        st.error(f"Error fetching metric types: {e}")
        return []
    finally:
        if conn:
            conn.close()

def delete_client_metrics(client_id: int, quarter: int, year: int) -> bool:
    """Delete metrics for a specific client, quarter, and year"""
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            DELETE FROM client_metrics 
            WHERE client_id = %s AND quarter = %s AND year = %s
        """, (client_id, quarter, year))
        
        conn.commit()
        return True
        
    except Exception as e:
        if conn:
            conn.rollback()
        st.error(f"Error deleting metrics: {e}")
        return False
    finally:
        if conn:
            conn.close()
