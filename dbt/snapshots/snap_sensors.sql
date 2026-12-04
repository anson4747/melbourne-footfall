{% snapshot snap_sensors %}
{{
    config(
        target_schema='snapshots',
        unique_key='location_id',
        strategy='check',
        check_cols=['sensor_description', 'status_code', 'location_type', 'latitude', 'longitude'],
        invalidate_hard_deletes=True
    )
}}
-- SCD type 2 history of the sensor register. The source has no reliable
-- updated_at column, so changes are detected by comparing tracked columns.
select location_id, sensor_code, sensor_description, installed_on, location_type,
       status_code, status, direction_1_label, direction_2_label, latitude, longitude
from {{ ref('stg_sensors') }}
{% endsnapshot %}
