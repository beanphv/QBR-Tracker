import streamlit as st
import os
from database import init_database, get_db_connection
from components.dashboard import render_dashboard
from components.client_view import render_client_view
from components.data_upload import render_data_upload

# Page configuration
st.set_page_config(
    page_title="Quarterly Business Review Tracker",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize database on startup
@st.cache_resource
def initialize_app():
    """Initialize the application and database"""
    try:
        init_database()
        return True
    except Exception as e:
        st.error(f"Database initialization failed: {e}")
        return False

def main():
    """Main application function"""
    
    # Initialize the application
    if not initialize_app():
        st.stop()
    
    # Application header
    st.title("📊 Quarterly Business Review Tracker")
    st.markdown("---")
    
    # Sidebar navigation
    st.sidebar.title("Navigation")
    
    # Main navigation options
    page = st.sidebar.selectbox(
        "Select View",
        ["Dashboard", "Client View", "Data Upload"],
        key="main_navigation"
    )
    
    # Role-based access simulation (can be enhanced with actual authentication)
    user_role = st.sidebar.selectbox(
        "User Role",
        ["Admin", "Analyst"],
        key="user_role"
    )
    
    st.sidebar.markdown("---")
    
    # Render selected page
    try:
        if page == "Dashboard":
            render_dashboard()
        elif page == "Client View":
            render_client_view()
        elif page == "Data Upload":
            if user_role == "Admin":
                render_data_upload()
            else:
                st.error("⚠️ Access denied. Data upload is restricted to Admin users only.")
    except Exception as e:
        st.error(f"An error occurred: {e}")
        st.exception(e)

if __name__ == "__main__":
    main()
