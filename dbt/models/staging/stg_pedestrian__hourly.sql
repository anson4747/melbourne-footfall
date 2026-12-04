-- One row per sensor per hour. If the same hour was extracted more than once
-- (incremental runs overlap by design), keep the most recent extract.
with source as (
    select
        cast(payload->>'location_id' as integer)              as location_id,
        cast(left(payload->>'sensing_date', 10) as date)      as sensing_date,
        cast(payload->>'hourday' as integer)                  as hour_of_day,
        cast(payload->>'direction_1' as integer)              as direction_1_count,
        cast(payload->>'direction_2' as integer)              as direction_2_count,
        cast(payload->>'pedestriancount' as integer)          as pedestrian_count,
        _extracted_at,
        _source_file
    from {{ source('bronze', 'pedestrian_hourly') }}
),

deduped as (
    select *
    from source
    qualify row_number() over (
        partition by location_id, sensing_date, hour_of_day
        order by _extracted_at desc, _source_file desc
    ) = 1
)

select
    location_id,
    sensing_date,
    hour_of_day,
    sensing_date + to_hours(hour_of_day)  as sensing_hour_ts,
    direction_1_count,
    direction_2_count,
    pedestrian_count,
    _extracted_at
from deduped
