with spine as (
    select cast(range as date) as date_day
    from range(date '2024-01-01', date '2027-12-31' + interval 1 day, interval 1 day)
),

holidays as (
    select holiday_date, string_agg(holiday_name, ' / ') as holiday_name
    from {{ ref('vic_public_holidays') }}
    group by 1
)

select
    s.date_day,
    year(s.date_day)                         as year,
    month(s.date_day)                        as month,
    monthname(s.date_day)                    as month_name,
    isodow(s.date_day)                       as iso_day_of_week,
    dayname(s.date_day)                      as day_name,
    weekofyear(s.date_day)                   as iso_week,
    isodow(s.date_day) in (6, 7)             as is_weekend,
    h.holiday_date is not null               as is_public_holiday,
    h.holiday_name,
    case
        when h.holiday_date is not null then 'Public holiday'
        when isodow(s.date_day) in (6, 7) then 'Weekend'
        else 'Weekday'
    end                                      as day_type,
    -- Southern hemisphere seasons
    case
        when month(s.date_day) in (12, 1, 2) then 'Summer'
        when month(s.date_day) in (3, 4, 5) then 'Autumn'
        when month(s.date_day) in (6, 7, 8) then 'Winter'
        else 'Spring'
    end                                      as season
from spine s
left join holidays h on h.holiday_date = s.date_day
