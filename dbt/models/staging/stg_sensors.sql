select
    cast(payload->>'location_id' as integer)        as location_id,
    payload->>'sensor_name'                         as sensor_code,
    payload->>'sensor_description'                  as sensor_description,
    cast(payload->>'installation_date' as date)     as installed_on,
    payload->>'location_type'                       as location_type,
    payload->>'status'                              as status_code,
    case payload->>'status' when 'A' then 'Active' when 'I' then 'Inactive' else 'Unknown' end as status,
    payload->>'direction_1'                         as direction_1_label,
    payload->>'direction_2'                         as direction_2_label,
    cast(payload->>'latitude' as double)            as latitude,
    cast(payload->>'longitude' as double)           as longitude,
    _extracted_at
from {{ source('bronze', 'sensors') }}
qualify row_number() over (partition by location_id order by _extracted_at desc, _source_file desc) = 1
