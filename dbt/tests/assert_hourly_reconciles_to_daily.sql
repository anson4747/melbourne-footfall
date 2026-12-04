-- Cross source reconciliation: summing the raw hourly feed must give exactly
-- the server side daily total for every sensor-day the two feeds share
-- (excluding the newest, still loading, day).
with hourly as (
    select location_id, sensing_date, sum(pedestrian_count) as hourly_total
    from {{ ref('stg_pedestrian__hourly') }}
    group by 1, 2
),

latest as (
    select max(sensing_date) as d from {{ ref('stg_pedestrian__hourly') }}
)

select h.*, d.pedestrian_count as daily_total
from hourly h
join {{ ref('stg_pedestrian__sensor_daily') }} d using (location_id, sensing_date)
cross join latest
where h.sensing_date < latest.d
  and h.hourly_total <> d.pedestrian_count
