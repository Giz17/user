"""
Community Health Trends Dashboard
A Streamlit application for analyzing health data and displaying medical news
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
import requests
from typing import Optional, Dict, Any
import json




# Try importing Supabase client
try:
    from supabase import create_client, Client
    SUPABASE_AVAILABLE = True
except ImportError:
    SUPABASE_AVAILABLE = False
    st.warning("⚠️ Supabase library not installed. Install with: pip install supabase")

# ============================================================================
# CONFIGURATION
# ============================================================================

# Supabase Configuration
SUPABASE_URL = "https://xmdgmslkfteyaiksdwhi.supabase.co"  # Replace with your Supabase URL
SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InhtZGdtc2xrZnRleWFpa3Nkd2hpIiwicm9sZSI6ImFub24iLCJpYXQiOjE3Njk2MzAwMzgsImV4cCI6MjA4NTIwNjAzOH0.AsdKpdczQlYPEoxy1YPYbeF7DBo0N_1K3ca0QU-U04Y"  # Replace with your Supabase anon key

# News API Configuration
NEWS_API_KEY = "1072955061774b17640564062900dd38"  # Replace with your News API key
NEWS_API_URL = "https://gnews.io/api/v4/top-headlines"  # NewsAPI endpoint

# Backup CSV file path
BACKUP_CSV_PATH = "dummy_data.csv"

# ============================================================================
# PAGE CONFIGURATION
# ============================================================================

st.set_page_config(
    page_title="Health Trends Dashboard",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ============================================================================
# SESSION STATE INITIALIZATION
# ============================================================================

if 'data_source' not in st.session_state:
    st.session_state.data_source = None
if 'health_data' not in st.session_state:
    st.session_state.health_data = None
if 'news_data' not in st.session_state:
    st.session_state.news_data = None

# ============================================================================
# DATA FETCHING FUNCTIONS
# ============================================================================

def connect_to_supabase() -> Optional[Client]:
    """
    Establish connection to Supabase
    Returns Supabase client or None if connection fails
    """
    try:
        if not SUPABASE_AVAILABLE:
            return None
        
        if SUPABASE_URL.startswith("https://your-project") or SUPABASE_KEY.startswith("your-"):
            st.sidebar.warning("⚠️ Please configure Supabase credentials")
            return None
        
        client: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
        return client
    except Exception as e:
        st.sidebar.error(f"❌ Supabase connection failed: {str(e)}")
        return None


def fetch_health_data_from_supabase(client: Client) -> Optional[pd.DataFrame]:
    """
    Fetch health reports data from Supabase
    """
    try:
        with st.spinner("Fetching data from Supabase..."):
            response = client.table('health_reports').select('*').execute()
            
            if response.data:
                df = pd.DataFrame(response.data)
                # Convert report_date column to datetime
                if 'report_date' in df.columns:
                    df['report_date'] = pd.to_datetime(df['report_date'])
                    df['date'] = df['report_date']  # Add alias for compatibility
                
                # Parse comma-separated symptoms text
                if 'symptoms' in df.columns:
                    df['symptoms_parsed'] = df['symptoms'].apply(
                        lambda x: [s.strip() for s in str(x).split(',')] if x else []
                    )
                
                return df
            else:
                st.warning("No data found in Supabase table")
                return None
    except Exception as e:
        st.error(f"Error fetching from Supabase: {str(e)}")
        return None


def load_backup_csv() -> Optional[pd.DataFrame]:
    """
    Load data from backup CSV file
    """
    try:
        with st.spinner("Loading backup CSV data..."):
            df = pd.read_csv(BACKUP_CSV_PATH)
            
            # Convert date column to datetime
            if 'date' in df.columns:
                df['date'] = pd.to_datetime(df['date'])
            
            # Parse symptoms column if it's a string representation of a list
            if 'symptoms' in df.columns and df['symptoms'].dtype == 'object':
                df['symptoms_parsed'] = df['symptoms'].apply(
                    lambda x: eval(x) if isinstance(x, str) and x.startswith('[') else [x]
                )
            else:
                df['symptoms_parsed'] = df['symptoms'].apply(lambda x: [x])
            
            return df
    except FileNotFoundError:
        st.error(f"❌ Backup CSV file not found: {BACKUP_CSV_PATH}")
        return create_dummy_data()
    except Exception as e:
        st.error(f"Error loading CSV: {str(e)}")
        return create_dummy_data()


def create_dummy_data() -> pd.DataFrame:
    """
    Create dummy health data for demonstration
    """
    import random
    
    symptoms_list = ['Fever', 'Cough', 'Headache', 'Fatigue', 'Sore Throat', 
                     'Nausea', 'Body Ache', 'Shortness of Breath', 'Dizziness']
    areas = ['North District', 'South District', 'East District', 'West District', 'Central']
    lifestyles = ['Sedentary', 'Active', 'Moderate', 'Very Active']
    
    # Generate 500 records
    data = []
    start_date = datetime.now() - timedelta(days=180)
    
    for i in range(500):
        date = start_date + timedelta(days=random.randint(0, 180))
        data.append({
            'date': date,
            'symptoms': random.choice(symptoms_list),
            'age': random.randint(18, 80),
            'lifestyle': random.choice(lifestyles),
            'area': random.choice(areas)
        })
    
    df = pd.DataFrame(data)
    df['symptoms_parsed'] = df['symptoms'].apply(lambda x: [x])
    
    st.info("ℹ️ Using generated dummy data for demonstration")
    return df


def fetch_health_data() -> pd.DataFrame:
    """
    Main function to fetch health data with fallback mechanism
    """
    # Try Supabase first
    # if SUPABASE_AVAILABLE:
    #     client = connect_to_supabase()
    #     if client:
    #         df = fetch_health_data_from_supabase(client)
    #         if df is not None and not df.empty:
    #             st.session_state.data_source = "Supabase"
    #             return df
    
    # Fallback to CSV
    st.sidebar.info("📁 Using backup CSV data")
    df = load_backup_csv()
    st.session_state.data_source = "Backup CSV"
    return df


def fetch_medical_news() -> list:
    """
    Fetch medical and health news from GNews API
    """
    try:
        if NEWS_API_KEY == "your-news-api-key":
            return get_dummy_news()
        
        with st.spinner("Fetching latest medical news..."):
            # GNews API parameters
            params = {
                'q': 'health',  # Search query
                'token': NEWS_API_KEY,  # API token
                'lang': 'en',  # Language
                'max': 20  # Max results
            }
            
            response = requests.get(NEWS_API_URL, params=params, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            
            if data.get('articles'):
                return data.get('articles', [])
            else:
                st.warning("No news articles found")
                return get_dummy_news()
                
    except requests.exceptions.RequestException as e:
        st.sidebar.warning(f"⚠️ Could not fetch live news. Showing sample news.")
        return get_dummy_news()
    except Exception as e:
        st.sidebar.warning(f"⚠️ Could not fetch live news. Showing sample news.")
        return get_dummy_news()


def get_dummy_news() -> list:
    """
    Return dummy news data for demonstration
    """
    return [
        {
            'title': 'New Study Reveals Benefits of Daily Exercise',
            'description': 'Researchers found that 30 minutes of daily exercise can significantly improve cardiovascular health.',
            'source': {'name': 'Health Journal'},
            'publishedAt': '2026-01-28T10:00:00Z',
            'url': 'https://example.com/news1'
        },
        {
            'title': 'Breakthrough in Cancer Treatment Announced',
            'description': 'Scientists develop new immunotherapy approach showing promising results in clinical trials.',
            'source': {'name': 'Medical News Today'},
            'publishedAt': '2026-01-27T14:30:00Z',
            'url': 'https://example.com/news2'
        },
        {
            'title': 'Mental Health Awareness Campaign Launched',
            'description': 'Global initiative aims to reduce stigma and improve access to mental health services.',
            'source': {'name': 'Health Times'},
            'publishedAt': '2026-01-26T09:15:00Z',
            'url': 'https://example.com/news3'
        }
    ]

# ============================================================================
# DATA PROCESSING FUNCTIONS
# ============================================================================

def process_symptom_frequency(df: pd.DataFrame) -> pd.DataFrame:
    """
    Calculate frequency of each symptom
    """
    if 'symptoms_parsed' in df.columns:
        all_symptoms = []
        for symptoms in df['symptoms_parsed']:
            all_symptoms.extend(symptoms)
    else:
        all_symptoms = df['symptoms'].tolist()
    
    symptom_counts = pd.Series(all_symptoms).value_counts().reset_index()
    symptom_counts.columns = ['Symptom', 'Count']
    return symptom_counts


def process_area_trends(df: pd.DataFrame) -> pd.DataFrame:
    """
    Calculate cases by area
    """
    area_counts = df['area'].value_counts().reset_index()
    area_counts.columns = ['Area', 'Cases']
    return area_counts


def process_time_series(df: pd.DataFrame) -> pd.DataFrame:
    """
    Group data by date for time series analysis
    """
    if 'date' not in df.columns:
        return pd.DataFrame()
    
    time_series = df.groupby(df['date'].dt.date).size().reset_index()
    time_series.columns = ['Date', 'Cases']
    time_series['Date'] = pd.to_datetime(time_series['Date'])
    return time_series.sort_values('Date')


def create_heatmap_data(df: pd.DataFrame) -> pd.DataFrame:
    """
    Create area vs symptom frequency matrix for heatmap
    """
    if 'symptoms_parsed' in df.columns:
        # Expand symptoms for each row
        rows = []
        for _, row in df.iterrows():
            for symptom in row['symptoms_parsed']:
                rows.append({'area': row['area'], 'symptom': symptom})
        expanded_df = pd.DataFrame(rows)
    else:
        expanded_df = df[['area', 'symptoms']].copy()
        expanded_df.columns = ['area', 'symptom']
    
    # Create pivot table
    heatmap_data = expanded_df.groupby(['area', 'symptom']).size().reset_index(name='count')
    heatmap_pivot = heatmap_data.pivot(index='area', columns='symptom', values='count').fillna(0)
    
    return heatmap_pivot

# ============================================================================
# VISUALIZATION FUNCTIONS
# ============================================================================

def create_symptom_bar_chart(symptom_df: pd.DataFrame, top_n: int = 10):
    """
    Create bar chart for top symptoms
    """
    top_symptoms = symptom_df.head(top_n)
    
    fig = px.bar(
        top_symptoms,
        x='Symptom',
        y='Count',
        title=f'Top {top_n} Reported Symptoms',
        color='Count',
        color_continuous_scale='Blues',
        labels={'Count': 'Number of Reports'}
    )
    
    fig.update_layout(
        xaxis_tickangle=-45,
        height=400,
        showlegend=False
    )
    
    return fig


def create_time_series_chart(time_df: pd.DataFrame):
    """
    Create line chart for cases over time
    """
    fig = px.line(
        time_df,
        x='Date',
        y='Cases',
        title='Health Reports Over Time',
        markers=True
    )
    
    fig.update_traces(line_color='#1f77b4', line_width=2)
    fig.update_layout(
        height=400,
        xaxis_title='Date',
        yaxis_title='Number of Cases'
    )
    
    return fig


def create_heatmap(heatmap_data: pd.DataFrame):
    """
    Create heatmap for area vs symptom frequency
    """
    fig = go.Figure(data=go.Heatmap(
        z=heatmap_data.values,
        x=heatmap_data.columns,
        y=heatmap_data.index,
        colorscale='YlOrRd',
        colorbar=dict(title="Count")
    ))
    
    fig.update_layout(
        title='Symptom Distribution by Area',
        xaxis_title='Symptom',
        yaxis_title='Area',
        height=500,
        xaxis_tickangle=-45
    )
    
    return fig


def create_area_pie_chart(area_df: pd.DataFrame):
    """
    Create pie chart for area distribution
    """
    fig = px.pie(
        area_df,
        values='Cases',
        names='Area',
        title='Case Distribution by Area',
        hole=0.4
    )
    
    fig.update_layout(height=400)
    return fig

# ============================================================================
# FILTER FUNCTIONS
# ============================================================================

def apply_filters(df: pd.DataFrame, selected_area: str, selected_symptom: str, 
                  date_range: tuple, age_range: tuple) -> pd.DataFrame:
    """
    Apply all selected filters to the dataframe
    """
    filtered_df = df.copy()
    
    # Area filter
    if selected_area != "All":
        filtered_df = filtered_df[filtered_df['area'] == selected_area]
    
    # Symptom filter
    if selected_symptom != "All":
        if 'symptoms_parsed' in filtered_df.columns:
            filtered_df = filtered_df[
                filtered_df['symptoms_parsed'].apply(lambda x: selected_symptom in x)
            ]
        else:
            filtered_df = filtered_df[filtered_df['symptoms'] == selected_symptom]
    
    # Date range filter
    if 'date' in filtered_df.columns:
        filtered_df = filtered_df[
            (filtered_df['date'].dt.date >= date_range[0]) & 
            (filtered_df['date'].dt.date <= date_range[1])
        ]
    
    # Age range filter
    if 'age' in filtered_df.columns:
        filtered_df = filtered_df[
            (filtered_df['age'] >= age_range[0]) & 
            (filtered_df['age'] <= age_range[1])
        ]
    
    return filtered_df

# ============================================================================
# MAIN APP LAYOUT
# ============================================================================

def main():
    """
    Main application function
    """
    
    # Header
    st.title("🏥 Community Health Trends Dashboard")
    st.markdown("---")
    
    # ========================================================================
    # SIDEBAR
    # ========================================================================
    
    with st.sidebar:
        st.header("⚙️ Configuration")
        
        # Connection Status
        st.subheader("📡 Data Source")
        if st.session_state.data_source:
            if st.session_state.data_source == "Supabase":
                st.success(f"✅ Connected to {st.session_state.data_source}")
            else:
                st.info(f"📁 Using {st.session_state.data_source}")
        else:
            st.warning("⏳ No data loaded yet")
        
        st.markdown("---")
        
        # Refresh Data Button
        if st.button("🔄 Refresh Health Data", use_container_width=True):
            with st.spinner("Refreshing data..."):
                st.session_state.health_data = fetch_health_data()
                st.rerun()
        
        # Refresh News Button
        if st.button("🔄 Refresh News", use_container_width=True):
            with st.spinner("Refreshing news..."):
                st.session_state.news_data = fetch_medical_news()
                st.rerun()
        
        st.markdown("---")
        
        # Load data if not already loaded
        if st.session_state.health_data is None:
            st.session_state.health_data = fetch_health_data()
        
        df = st.session_state.health_data
        
        # Filters Section
        if df is not None and not df.empty:
            st.subheader("🔍 Filters")
            
            # Area Filter
            areas = ["All"] + sorted(df['area'].unique().tolist())
            selected_area = st.selectbox("Area", areas)
            
            # Symptom Filter
            if 'symptoms_parsed' in df.columns:
                all_symptoms = set()
                for symptoms in df['symptoms_parsed']:
                    all_symptoms.update(symptoms)
                symptoms = ["All"] + sorted(list(all_symptoms))
            else:
                symptoms = ["All"] + sorted(df['symptoms'].unique().tolist())
            selected_symptom = st.selectbox("Symptom", symptoms)
            
            # Date Range Filter
            if 'date' in df.columns:
                min_date = df['date'].min().date()
                max_date = df['date'].max().date()
                
                date_range = st.date_input(
                    "Date Range",
                    value=(min_date, max_date),
                    min_value=min_date,
                    max_value=max_date
                )
                
                # Handle single date selection
                if isinstance(date_range, tuple) and len(date_range) == 2:
                    pass
                else:
                    date_range = (date_range, date_range)
            else:
                date_range = (datetime.now().date(), datetime.now().date())
            
            # Age Range Filter
            if 'age' in df.columns:
                min_age = int(df['age'].min())
                max_age = int(df['age'].max())
                
                # Ensure min_value < max_value for slider
                if min_age == max_age:
                    st.info(f"All ages in the dataset are {min_age}")
                    age_range = (min_age, max_age)
                else:
                    age_range = st.slider(
                        "Age Range",
                        min_value=min_age,
                        max_value=max_age,
                        value=(min_age, max_age)
                    )
            else:
                age_range = (0, 100)
            
            # Apply filters
            filtered_df = apply_filters(df, selected_area, selected_symptom, date_range, age_range)
            
            st.markdown("---")
            st.metric("📊 Filtered Records", len(filtered_df))
            st.metric("📋 Total Records", len(df))
    
    # ========================================================================
    # MAIN CONTENT TABS
    # ========================================================================
    
    tab1, tab2 = st.tabs(["📊 Trends Dashboard", "📰 Medical News"])
    
    # ========================================================================
    # TAB 1: TRENDS DASHBOARD
    # ========================================================================
    
    with tab1:
        if df is None or df.empty:
            st.warning("⚠️ No health data available. Please check your data source.")
            return
        
        st.header("Health Trends Analysis")
        
        # Show data info
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Total Reports", len(filtered_df))
        with col2:
            st.metric("Unique Areas", filtered_df['area'].nunique())
        with col3:
            if 'symptoms_parsed' in filtered_df.columns:
                unique_symptoms = set()
                for symptoms in filtered_df['symptoms_parsed']:
                    unique_symptoms.update(symptoms)
                st.metric("Unique Symptoms", len(unique_symptoms))
            else:
                st.metric("Unique Symptoms", filtered_df['symptoms'].nunique())
        with col4:
            if 'age' in filtered_df.columns:
                st.metric("Avg Age", f"{filtered_df['age'].mean():.1f}")
        
        st.markdown("---")
        
        # Symptom Frequency Analysis
        st.subheader("🔍 Symptom Frequency Analysis")
        symptom_df = process_symptom_frequency(filtered_df)
        
        col1, col2 = st.columns([2, 1])
        with col1:
            fig_symptoms = create_symptom_bar_chart(symptom_df)
            st.plotly_chart(fig_symptoms, use_container_width=True)
        with col2:
            st.dataframe(symptom_df, use_container_width=True, height=400)
        
        st.markdown("---")
        
        # Time Series Analysis
        if 'date' in filtered_df.columns:
            st.subheader("📈 Trend Over Time")
            time_df = process_time_series(filtered_df)
            if not time_df.empty:
                fig_time = create_time_series_chart(time_df)
                st.plotly_chart(fig_time, use_container_width=True)
        
        st.markdown("---")
        
        # Area Analysis
        st.subheader("🗺️ Geographic Distribution")
        area_df = process_area_trends(filtered_df)
        
        col1, col2 = st.columns(2)
        with col1:
            fig_area_pie = create_area_pie_chart(area_df)
            st.plotly_chart(fig_area_pie, use_container_width=True)
        with col2:
            st.dataframe(area_df, use_container_width=True, height=400)
        
        st.markdown("---")
        
        # Heatmap
        st.subheader("🔥 Area vs Symptom Heatmap")
        heatmap_data = create_heatmap_data(filtered_df)
        if not heatmap_data.empty:
            fig_heatmap = create_heatmap(heatmap_data)
            st.plotly_chart(fig_heatmap, use_container_width=True)
        else:
            st.info("Not enough data to generate heatmap")
        
        # Raw Data
        with st.expander("📋 View Raw Data"):
            st.dataframe(filtered_df, use_container_width=True)
    
    # ========================================================================
    # TAB 2: MEDICAL NEWS
    # ========================================================================
    
    with tab2:
        st.header("Latest Medical News")
        
        # Load news if not already loaded
        if st.session_state.news_data is None:
            st.session_state.news_data = fetch_medical_news()
        
        news_articles = st.session_state.news_data
        
        if not news_articles:
            st.warning("⚠️ No news articles available")
            return
        
        # Display news articles
        for i, article in enumerate(news_articles):
            with st.container():
                col1, col2 = st.columns([3, 1])
                
                with col1:
                    # Title
                    st.markdown(f"### {article.get('title', 'No Title')}")
                    
                    # Description
                    description = article.get('description', 'No description available')
                    st.markdown(description)
                    
                    # Source and Date
                    source = article.get('source', {}).get('name', 'Unknown Source')
                    published = article.get('publishedAt', '')
                    
                    if published:
                        try:
                            pub_date = datetime.fromisoformat(published.replace('Z', '+00:00'))
                            formatted_date = pub_date.strftime('%B %d, %Y %I:%M %p')
                        except:
                            formatted_date = published
                    else:
                        formatted_date = 'Unknown date'
                    
                    st.caption(f"**Source:** {source} | **Published:** {formatted_date}")
                    
                    # URL
                    url = article.get('url', '#')
                    st.markdown(f"[🔗 Read full article]({url})")
                
                with col2:
                    # Image (if available)
                    image_url = article.get('urlToImage')
                    if image_url:
                        try:
                            st.image(image_url, use_container_width=True)
                        except:
                            st.info("📷 Image unavailable")
                
                st.markdown("---")
        
        # Show article count
        st.success(f"📰 Showing {len(news_articles)} articles")

# ============================================================================
# RUN APPLICATION
# ============================================================================

if __name__ == "__main__":
    main()
