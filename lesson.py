"""Session 8: type here while you follow the guide. Start the app once with:

    py -m streamlit run lesson.py 

Then save this file with Ctrl+S, and the page updates by itself.
"""
import streamlit as st
import pandas as pd
import plotly.express as px
import time

st.title("City Bike Stations")
@st.cache_data
def load_stations():
    time.sleep(2)  # pretend the file is large
    return pd.read_csv("data/stations.csv")


df = load_stations()
with st.sidebar:
    borough = st.selectbox("Borough", sorted(df.borough.unique()))

selection = df[df.borough == borough]

left, right = st.columns(2)
left.metric("Stations", len(selection))
right.metric("Mean trips per day", round(selection.trips_per_day.mean(), 1))

fig = px.histogram(selection, x="trips_per_day", nbins=40)

chart_tab, table_tab = st.tabs(["Chart", "Table"])
with chart_tab:
    st.plotly_chart(fig)
with table_tab:
    st.dataframe(selection)

st.caption(f"This script last ran at {pd.Timestamp.now():%H:%M:%S}")