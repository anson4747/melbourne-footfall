-- How much does rain cost the CBD in foot traffic?
-- Compares each rain bucket with dry days of the same day type, using
-- pedestrians per active sensor so sensor outages don't skew the result.
with days as (
    select
        *,
        case
            when rain_mm < 1 then '1. Dry (<1mm)'
            when rain_mm < 5 then '2. Light (1-5mm)'
            when rain_mm < 15 then '3. Moderate (5-15mm)'
            else '4. Heavy (15mm+)'
        end as rain_bucket,
        case
            when temp_max_c < 15 then '1. Cold (<15C)'
            when temp_max_c < 25 then '2. Mild (15-25C)'
            when temp_max_c < 33 then '3. Warm (25-33C)'
            else '4. Hot (33C+)'
        end as temp_bucket
    from {{ ref('mart_city_daily') }}
    where day_type <> 'Public holiday'
),

by_rain as (
    select day_type, 'rain' as factor, rain_bucket as bucket, count(*) as days,
           avg(pedestrians_per_sensor) as avg_pedestrians_per_sensor
    from days group by all
),

by_temp as (
    select day_type, 'temperature' as factor, temp_bucket as bucket, count(*) as days,
           avg(pedestrians_per_sensor) as avg_pedestrians_per_sensor
    from days group by all
),

combined as (
    select * from by_rain union all select * from by_temp
),

baseline as (
    select day_type, factor, avg_pedestrians_per_sensor as baseline
    from combined
    where bucket in ('1. Dry (<1mm)', '2. Mild (15-25C)')
)

select
    c.factor,
    c.day_type,
    c.bucket,
    c.days,
    round(c.avg_pedestrians_per_sensor, 0) as avg_pedestrians_per_sensor,
    round(100.0 * (c.avg_pedestrians_per_sensor / b.baseline - 1), 1) as pct_vs_baseline
from combined c
join baseline b using (day_type, factor)
order by c.factor, c.day_type, c.bucket
