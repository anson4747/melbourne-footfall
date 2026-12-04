-- Operational view: which sensors are reliable right now?
-- Based on the most recent 28 complete days of the hourly feed.
with window_days as (
    select distinct sensing_date
    from {{ ref('int_sensor_day_completeness') }}
    where sensing_date < (select max(sensing_date) from {{ ref('int_sensor_day_completeness') }})
    order by sensing_date desc
    limit 28
),

stats as (
    select
        c.location_id,
        count(*)                                        as days_with_data,
        sum(c.hours_reported)                           as hours_reported,
        sum(case when c.is_complete_day then 1 else 0 end) as complete_days,
        max(c.sensing_date)                             as last_reported_date
    from {{ ref('int_sensor_day_completeness') }} c
    join window_days w using (sensing_date)
    group by 1
)

select
    s.location_id,
    s.sensor_description,
    coalesce(st.days_with_data, 0)                                        as days_with_data,
    round(100.0 * coalesce(st.hours_reported, 0) / (28 * 24), 1)          as hour_coverage_pct,
    coalesce(st.complete_days, 0)                                         as complete_days,
    st.last_reported_date,
    case
        when st.location_id is null then 'Offline'
        when 100.0 * st.hours_reported / (28 * 24) >= 95 then 'Healthy'
        when 100.0 * st.hours_reported / (28 * 24) >= 70 then 'Degraded'
        else 'Unreliable'
    end                                                                   as health_status
from {{ ref('dim_sensor') }} s
left join stats st using (location_id)
