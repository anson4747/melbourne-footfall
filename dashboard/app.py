"""Streamlit dashboard on top of the marts.

    streamlit run dashboard/app.py
"""
import os
from pathlib import Path

import duckdb
import pandas as pd
import streamlit as st

DB = os.getenv("FOOTFALL_WAREHOUSE", str(Path(__file__).resolve().parents[1] / "data" / "warehouse.duckdb"))

st.set_page_config(page_title="Melbourne CBD Footfall", layout="wide")


@st.cache_data
def q(sql: str) -> pd.DataFrame:
    with duckdb.connect(DB, read_only=True) as con:
        return con.execute(sql).df()


daily = q("select * from marts.mart_city_daily order by sensing_date")
latest = daily.iloc[-1]

st.title("Melbourne CBD Footfall")
st.caption(
    f"City of Melbourne Pedestrian Counting System and Open-Meteo weather. "
    f"{daily.sensing_date.min():%d %b %Y} to {daily.sensing_date.max():%d %b %Y}."
)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Latest complete day", f"{latest.pedestrian_count:,.0f}", f"{latest.yoy_change_pct:+.1f}% YoY" if pd.notna(latest.yoy_change_pct) else None)
c2.metric("7 day average", f"{latest.pedestrians_7d_avg:,.0f}")
c3.metric("Active sensors", int(latest.active_sensor_count))
health = q("select health_status, count(*) n from marts.mart_sensor_health group by 1").set_index("health_status").n
c4.metric("Healthy sensors", f"{health.get('Healthy', 0)} / {health.sum()}")

st.subheader("Daily foot traffic")
st.line_chart(daily.set_index("sensing_date")[["pedestrian_count", "pedestrians_7d_avg"]])

left, right = st.columns(2)
with left:
    st.subheader("Weather impact vs baseline")
    factor = st.radio("Factor", ["rain", "temperature"], horizontal=True)
    wi = q(f"select day_type, bucket, pct_vs_baseline, days from marts.mart_weather_impact where factor = '{factor}'")
    st.bar_chart(wi.pivot(index="bucket", columns="day_type", values="pct_vs_baseline"))
with right:
    st.subheader("Average hour of day")
    prof = q("select day_type, hour_of_day, avg_pedestrians_per_sensor from marts.mart_hourly_profile")
    st.line_chart(prof.pivot(index="hour_of_day", columns="day_type", values="avg_pedestrians_per_sensor"))

st.subheader("Sensors")
sensors = q("""
    select t.busyness_rank as rank, t.sensor_description as location, t.avg_daily_last_90d, t.yoy_change_pct,
           h.health_status, h.hour_coverage_pct, s.latitude as lat, s.longitude as lon
    from marts.mart_sensor_trends t
    join marts.mart_sensor_health h using (location_id)
    join marts.dim_sensor s using (location_id)
    order by rank
""")
st.map(sensors, latitude="lat", longitude="lon", size=30)
st.dataframe(sensors.drop(columns=["lat", "lon"]), hide_index=True, width="stretch")
