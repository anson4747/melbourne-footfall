-- Each hourly total must equal the two directional counts.
select *
from {{ ref('stg_pedestrian__hourly') }}
where direction_1_count + direction_2_count <> pedestrian_count
