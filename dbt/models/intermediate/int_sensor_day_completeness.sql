-- How many of the 24 hours each sensor actually reported on each day.
select
    location_id,
    sensing_date,
    count(*)                 as hours_reported,
    sum(pedestrian_count)    as pedestrian_count,
    count(*) >= {{ var('min_hours_for_complete_day') }} as is_complete_day
from {{ ref('stg_pedestrian__hourly') }}
group by 1, 2
