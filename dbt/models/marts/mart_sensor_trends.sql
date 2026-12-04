-- Busiest locations in the last 90 complete days and year on year change,
-- only for sensors with full coverage in both periods (like for like).
with bounds as (
    select max(sensing_date) - 1 as end_date from {{ ref('fct_footfall_daily') }}
),

periods as (
    select
        f.location_id,
        sum(case when f.sensing_date > b.end_date - 90 and f.sensing_date <= b.end_date
                 then f.pedestrian_count end)                                   as last_90d,
        count(case when f.sensing_date > b.end_date - 90 and f.sensing_date <= b.end_date
                   then 1 end)                                                  as days_last_90d,
        sum(case when f.sensing_date > b.end_date - 455 and f.sensing_date <= b.end_date - 365
                 then f.pedestrian_count end)                                   as prior_year_90d,
        count(case when f.sensing_date > b.end_date - 455 and f.sensing_date <= b.end_date - 365
                   then 1 end)                                                  as days_prior_year_90d
    from {{ ref('fct_footfall_daily') }} f
    cross join bounds b
    group by 1
)

select
    s.location_id,
    s.sensor_description,
    p.last_90d,
    round(p.last_90d / nullif(p.days_last_90d, 0), 0)                as avg_daily_last_90d,
    p.prior_year_90d,
    case when p.days_last_90d >= 85 and p.days_prior_year_90d >= 85
         then round(100.0 * ((p.last_90d / p.days_last_90d) / (p.prior_year_90d / p.days_prior_year_90d) - 1), 1)
    end                                                              as yoy_change_pct,
    rank() over (order by p.last_90d / nullif(p.days_last_90d, 0) desc nulls last) as busyness_rank
from periods p
join {{ ref('dim_sensor') }} s using (location_id)
where p.days_last_90d > 0
