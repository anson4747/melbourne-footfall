-- One row per day for the whole CBD: footfall, weather, calendar, trends.
with base as (
    select * from {{ ref('int_city_daily_enriched') }}
    where not is_partial_day
)

select
    b.*,
    avg(b.pedestrian_count) over (
        order by b.sensing_date rows between 6 preceding and current row
    ) as pedestrians_7d_avg,
    -- Same weekday one year earlier (364 days) for a like for like YoY
    ly.pedestrians_per_sensor as pedestrians_per_sensor_last_year,
    round(100.0 * (b.pedestrians_per_sensor / nullif(ly.pedestrians_per_sensor, 0) - 1), 1) as yoy_change_pct
from base b
left join base ly on ly.sensing_date = b.sensing_date - interval 364 day
