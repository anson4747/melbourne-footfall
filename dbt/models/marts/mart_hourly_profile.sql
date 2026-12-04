-- Average CBD footfall by hour of day for weekdays, weekends and holidays.
with city_hour as (
    select sensing_date, hour_of_day, day_type,
           sum(pedestrian_count) as pedestrians,
           count(distinct location_id) as sensors
    from {{ ref('fct_footfall_hourly') }}
    where sensing_date < (select max(sensing_date) from {{ ref('fct_footfall_hourly') }})
    group by all
)

select
    day_type,
    hour_of_day,
    count(distinct sensing_date)                 as days_observed,
    round(avg(pedestrians), 0)                   as avg_city_pedestrians,
    round(avg(pedestrians / sensors), 1)         as avg_pedestrians_per_sensor
from city_hour
group by all
order by day_type, hour_of_day
