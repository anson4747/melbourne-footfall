select * from {{ ref('fct_footfall_daily') }}
where sensing_date > current_date + 1
