-- Grain: one row per sensor per day, two years of history.
-- Completeness comes from the hourly feed where it overlaps.
select
    d.location_id,
    d.sensing_date,
    d.pedestrian_count,
    c.hours_reported,
    c.is_complete_day,
    dd.day_type,
    dd.is_weekend,
    dd.is_public_holiday
from {{ ref('stg_pedestrian__sensor_daily') }} d
left join {{ ref('int_sensor_day_completeness') }} c
    on c.location_id = d.location_id and c.sensing_date = d.sensing_date
left join {{ ref('dim_date') }} dd on dd.date_day = d.sensing_date
