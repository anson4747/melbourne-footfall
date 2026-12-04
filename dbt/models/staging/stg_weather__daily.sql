select
    cast(payload->>'date' as date)                   as weather_date,
    cast(payload->>'temperature_2m_max' as double)   as temp_max_c,
    cast(payload->>'temperature_2m_min' as double)   as temp_min_c,
    cast(payload->>'precipitation_sum' as double)    as rain_mm,
    cast(payload->>'wind_speed_10m_max' as double)   as wind_max_kmh,
    _extracted_at
from {{ source('bronze', 'weather_daily') }}
qualify row_number() over (partition by weather_date order by _extracted_at desc, _source_file desc) = 1
