"""Session 8: type here while you follow the guide. Start the app once with:

    streamlit run lesson.py

Then save this file with Ctrl+S, and the page updates by itself.
"""
import streamlit as st
import pandas as pd
import plotly.express as px

st.title("City Bike Stations")
df = pd.read_csv("data/stations.csv")
st.dataframe(df.head())
"""st.metric("Stations", len(df))
average_trips_per_day = round(sum(df["trips_per_day"]) / len(df), 1)
st.metric("Trips per day", average_trips_per_day)
st.metric("Mean trips per day", round(df.trips_per_day.mean(), 1))"""

borough = st.selectbox("Borough", sorted(df.borough.unique()))
selection = df[df.borough == borough]

st.metric("Stations", len(selection))
st.metric("Mean trips per day", round(selection.trips_per_day.mean(), 1), 
    delta = (round(selection.trips_per_day.mean() - df.trips_per_day.mean(), 1)))

fig = px.box(df, y="trips_per_day", title="Distribution of trips per day")
st.plotly_chart(fig)

fig = px.histogram(selection, x="trips_per_day", nbins=40)
fig.add_vline(x=df.trips_per_day.mean(), line_dash="dash")
st.plotly_chart(fig)