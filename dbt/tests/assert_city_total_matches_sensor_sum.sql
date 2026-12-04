-- The city wide daily figure must equal the sum of the per sensor figures.
with sensor_sum as (
    select sensing_date, sum(pedestrian_count) as total
    from {{ ref('stg_pedestrian__sensor_daily') }}
    group by 1
)

select c.sensing_date, c.pedestrian_count, s.total
from {{ ref('stg_pedestrian__city_daily') }} c
join sensor_sum s using (sensing_date)
where c.sensing_date < (select max(sensing_date) from {{ ref('stg_pedestrian__city_daily') }})
  and c.pedestrian_count <> s.total
