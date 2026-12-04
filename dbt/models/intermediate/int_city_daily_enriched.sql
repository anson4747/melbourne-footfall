-- City wide daily totals joined to calendar and weather. The newest date in
-- the feed is still being uploaded, so it is flagged as partial.
with city as (
    select * from {{ ref('stg_pedestrian__city_daily') }}
),

bounds as (
    select max(sensing_date) as latest_date from city
)

select
    c.sensing_date,
    c.pedestrian_count,
    c.active_sensor_count,
    -- Normalise by active sensors so days are comparable even when sensors
    -- are added, removed or offline.
    c.pedestrian_count / nullif(c.active_sensor_count, 0)  as pedestrians_per_sensor,
    c.sensing_date = b.latest_date                          as is_partial_day,
    d.day_type,
    d.day_name,
    d.is_weekend,
    d.is_public_holiday,
    d.holiday_name,
    d.season,
    w.temp_max_c,
    w.temp_min_c,
    w.rain_mm,
    w.wind_max_kmh
from city c
cross join bounds b
left join {{ ref('dim_date') }} d on d.date_day = c.sensing_date
left join {{ ref('stg_weather__daily') }} w on w.weather_date = c.sensing_date
