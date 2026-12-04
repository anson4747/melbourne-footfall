{{
    config(
        materialized='incremental',
        unique_key=['location_id', 'sensing_date', 'hour_of_day'],
        incremental_strategy='delete+insert',
        on_schema_change='append_new_columns'
    )
}}
-- Grain: one row per sensor per hour.
-- Incremental with a lookback window: late uploads and partial days get
-- reprocessed and replaced instead of duplicated.
select
    h.location_id,
    h.sensing_date,
    h.hour_of_day,
    h.sensing_hour_ts,
    h.direction_1_count,
    h.direction_2_count,
    h.pedestrian_count,
    d.day_type,
    h._extracted_at
from {{ ref('stg_pedestrian__hourly') }} h
left join {{ ref('dim_date') }} d on d.date_day = h.sensing_date
{% if is_incremental() %}
where h.sensing_date >= (
    select coalesce(max(sensing_date), date '1900-01-01') - {{ var('lookback_days') }}
    from {{ this }}
)
{% endif %}
