select
    cast(left(payload->>'sensing_date', 10) as date)  as sensing_date,
    cast(payload->>'t' as bigint)                     as pedestrian_count,
    cast(payload->>'s' as integer)                    as active_sensor_count,
    _extracted_at
from {{ source('bronze', 'pedestrian_city_daily') }}
qualify row_number() over (partition by sensing_date order by _extracted_at desc, _source_file desc) = 1
