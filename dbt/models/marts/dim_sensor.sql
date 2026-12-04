-- Current version of each sensor from the SCD2 snapshot, plus activity
-- dates observed in the long daily history.
with current_sensors as (
    select *
    from {{ ref('snap_sensors') }}
    where dbt_valid_to is null
),

activity as (
    select location_id, min(sensing_date) as first_seen_date, max(sensing_date) as last_seen_date
    from {{ ref('stg_pedestrian__sensor_daily') }}
    group by 1
)

select
    s.location_id,
    s.sensor_code,
    s.sensor_description,
    s.location_type,
    s.status,
    s.installed_on,
    s.direction_1_label,
    s.direction_2_label,
    s.latitude,
    s.longitude,
    a.first_seen_date,
    a.last_seen_date,
    s.dbt_valid_from as version_valid_from
from current_sensors s
left join activity a using (location_id)
