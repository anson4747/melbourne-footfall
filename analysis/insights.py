"""Turn the marts into charts and a short findings file.

    python analysis/insights.py

Writes PNG charts to docs/img/ and the headline numbers to docs/findings.md.
Every number is computed from the warehouse, nothing is typed in by hand.
"""
from __future__ import annotations

import os
from pathlib import Path

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DB = os.getenv("FOOTFALL_WAREHOUSE", str(ROOT / "data" / "warehouse.duckdb"))
IMG = ROOT / "docs" / "img"
IMG.mkdir(parents=True, exist_ok=True)

INK, MUTED, ACCENT, WARN = "#1f2a44", "#8a94a6", "#2f6fdf", "#d9534f"
plt.rcParams.update({
    "font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
    "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK,
})


def q(con, sql):
    return con.execute(sql).df()


def main() -> None:
    con = duckdb.connect(DB, read_only=True)

    # 1. Two year trend
    daily = q(con, "select sensing_date, pedestrian_count, pedestrians_7d_avg from marts.mart_city_daily order by 1")
    fig, ax = plt.subplots(figsize=(10, 3.6))
    ax.plot(daily.sensing_date, daily.pedestrian_count / 1e3, color=MUTED, lw=0.6, alpha=0.6, label="Daily")
    ax.plot(daily.sensing_date, daily.pedestrians_7d_avg / 1e3, color=ACCENT, lw=2, label="7 day average")
    ax.set_ylabel("Pedestrians counted (thousands)")
    ax.set_title("Melbourne CBD daily foot traffic, all sensors", loc="left", color=INK)
    ax.legend(frameon=False, loc="upper left", ncol=2)
    ax.set_ylim(top=daily.pedestrian_count.max() / 1e3 * 1.12)
    fig.tight_layout(); fig.savefig(IMG / "daily_trend.png", dpi=150); plt.close(fig)

    # 2. Rain impact
    rain = q(con, "select day_type, bucket, pct_vs_baseline, days from marts.mart_weather_impact where factor = 'rain' order by bucket")
    fig, ax = plt.subplots(figsize=(8, 3.6))
    buckets = list(dict.fromkeys(rain.bucket))
    width = 0.38
    for i, (dt, colour) in enumerate([("Weekday", ACCENT), ("Weekend", WARN)]):
        sub = rain[rain.day_type == dt].set_index("bucket").reindex(buckets)
        xs = [j + (i - 0.5) * width for j in range(len(buckets))]
        bars = ax.bar(xs, sub.pct_vs_baseline, width, color=colour, label=dt)
        for b, v in zip(bars, sub.pct_vs_baseline):
            if v:
                ax.annotate(f"{v:.0f}%", (b.get_x() + b.get_width() / 2, v), ha="center", va="top", fontsize=8,
                            xytext=(0, -3), textcoords="offset points", color=INK)
    ax.axhline(0, color=MUTED, lw=0.8)
    ax.set_xticks(range(len(buckets)), [b.split(". ")[1] for b in buckets])
    ax.set_ylabel("Foot traffic vs dry days (%)")
    ax.set_ylim(rain.pct_vs_baseline.min() - 4, 1)
    ax.set_title("Rain empties the CBD, especially on weekends", loc="left", color=INK)
    ax.legend(frameon=False)
    fig.tight_layout(); fig.savefig(IMG / "rain_impact.png", dpi=150); plt.close(fig)

    # 3. Hourly profile
    prof = q(con, "select day_type, hour_of_day, avg_pedestrians_per_sensor from marts.mart_hourly_profile order by 1, 2")
    fig, ax = plt.subplots(figsize=(8, 3.6))
    for dt, colour in [("Weekday", ACCENT), ("Weekend", WARN), ("Public holiday", MUTED)]:
        sub = prof[prof.day_type == dt]
        if len(sub):
            ax.plot(sub.hour_of_day, sub.avg_pedestrians_per_sensor, color=colour, lw=2, label=dt)
    ax.set_xticks(range(0, 24, 3))
    ax.set_xlabel("Hour of day"); ax.set_ylabel("Pedestrians per sensor")
    ax.set_title("Weekdays peak at the evening commute, weekends at lunch", loc="left", color=INK)
    ax.legend(frameon=False)
    fig.tight_layout(); fig.savefig(IMG / "hourly_profile.png", dpi=150); plt.close(fig)

    # 4. Sensor health
    health = q(con, "select health_status, count(*) n from marts.mart_sensor_health group by 1")
    order = ["Healthy", "Degraded", "Unreliable", "Offline"]
    health = health.set_index("health_status").reindex(order).fillna(0)
    fig, ax = plt.subplots(figsize=(6, 2.6))
    ax.barh(order[::-1], health.n[::-1], color=[MUTED, WARN, "#f0ad4e", ACCENT])
    for i, v in enumerate(health.n[::-1]):
        ax.annotate(f"{int(v)}", (v, i), xytext=(4, 0), textcoords="offset points", va="center")
    ax.set_xlabel("Sensors in register")
    ax.set_title("Sensor health, last 28 complete days", loc="left", color=INK)
    fig.tight_layout(); fig.savefig(IMG / "sensor_health.png", dpi=150); plt.close(fig)

    # Headline numbers
    rain_days = q(con, """
        with typical as (
            select day_name, day_type, median(pedestrians_per_sensor) m
            from marts.mart_city_daily where rain_mm < 1 group by all
        )
        select c.sensing_date, c.day_name, c.rain_mm,
               round(100 * (c.pedestrians_per_sensor / t.m - 1), 0) as pct
        from marts.mart_city_daily c
        join typical t using (day_name, day_type)
        where c.rain_mm >= 15
    """)
    worst = rain_days.sort_values("pct").iloc[0]
    wettest = rain_days.sort_values("rain_mm", ascending=False).iloc[0]
    peaks = q(con, """
        select day_type, arg_max(hour_of_day, avg_pedestrians_per_sensor) as peak_hour
        from marts.mart_hourly_profile group by 1
    """).set_index("day_type").peak_hour
    rain_w = rain.set_index(["day_type", "bucket"]).pct_vs_baseline
    temp = q(con, "select day_type, bucket, pct_vs_baseline from marts.mart_weather_impact where factor = 'temperature'") \
        .set_index(["day_type", "bucket"]).pct_vs_baseline
    span = q(con, "select min(sensing_date) a, max(sensing_date) b, count(*) n, sum(pedestrian_count) total from marts.mart_city_daily").iloc[0]
    rows = q(con, """
        select (select count(*) from bronze.pedestrian_hourly) h,
               (select count(*) from bronze.pedestrian_sensor_daily) d,
               (select count(*) from marts.dim_sensor) s
    """).iloc[0]
    hc = health.n.astype(int)
    top = q(con, "select sensor_description, avg_daily_last_90d from marts.mart_sensor_trends order by busyness_rank limit 1").iloc[0]

    def hour(h: int) -> str:
        return f"{(h % 12) or 12}{'am' if h < 12 else 'pm'}"

    findings = f"""# Findings

Generated by `analysis/insights.py` from the warehouse. Period: {span.a:%d %b %Y} to {span.b:%d %b %Y}
({span.n} complete days, {span.total / 1e6:,.0f} million pedestrian counts). Built from {rows.h:,} hourly
records and {rows.d:,} sensor-day records covering {rows.s} registered sensors.

* **Heavy rain (15mm+) cuts CBD foot traffic by {abs(rain_w[('Weekend', '4. Heavy (15mm+)')]):.0f}% on weekends
  and {abs(rain_w[('Weekday', '4. Heavy (15mm+)')]):.0f}% on weekdays** compared with dry days of the same type.
  Commuters still have to come in; weekend visitors stay home.
* **Worst rain day for footfall: {worst.sensing_date:%a %d %b %Y}** ({worst.rain_mm:.1f}mm) had {abs(worst.pct):.0f}% fewer
  pedestrians per sensor than a typical dry {worst.day_name}. Yet the wettest day of all ({wettest.sensing_date:%a %d %b %Y},
  {wettest.rain_mm:.1f}mm) was only {abs(wettest.pct):.0f}% down: a daily rain total hides *when* it rained. Hourly
  weather is the obvious next feature.
* **Heat hurts as much as rain:** days of 33C or more are {abs(temp[('Weekday', '4. Hot (33C+)')]):.0f}% quieter on
  weekdays, while warm 25 to 33C weekdays are {temp[('Weekday', '3. Warm (25-33C)')]:+.0f}% busier than mild ones.
* **Weekdays peak at {hour(int(peaks['Weekday']))}** (the evening commute); **weekends peak at {hour(int(peaks['Weekend']))}**.
* **Busiest location:** {top.sensor_description}, about {top.avg_daily_last_90d:,.0f} pedestrians a day over the last 90 days.
* **Data quality:** of {int(hc.sum())} sensors in the register, {hc['Healthy']} were healthy (95%+ of hours reported) over the
  last 28 days, {hc['Degraded']} degraded, {hc['Unreliable']} unreliable and {hc['Offline']} sent no data at all. This is
  why every comparison in the marts uses pedestrians per active sensor instead of raw totals.

Weather effects are averages across days, not a causal model: rainy days also cluster in cooler months.
"""
    (ROOT / "docs" / "findings.md").write_text(findings)
    print(findings)


if __name__ == "__main__":
    main()
