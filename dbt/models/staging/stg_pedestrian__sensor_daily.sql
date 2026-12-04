with source as (
    select
        cast(payload->>'location_id' as integer)          as location_id,
        cast(left(payload->>'sensing_date', 10) as date)  as sensing_date,
        cast(payload->>'t' as bigint)                     as pedestrian_count,
        _extracted_at,
        _source_file
    from {{ source('bronze', 'pedestrian_sensor_daily') }}
)

select location_id, sensing_date, pedestrian_count, _extracted_at
from source
qualify row_number() over (
    partition by location_id, sensing_date
    order by _extracted_at desc, _source_file desc
) = 1
