{{ config(materialized='table') }}

with base as (
    select * from {{ ref('int_t100_enriched') }}
)

select
    year,
    month,
    flight_month,
    origin,
    origin_metro,
    dest,
    dest_metro,
    marketing_carrier,
    marketing_carrier_name,
    marketing_carrier_type,
    operating_carrier,
    is_regional_operated,
    avg(distance_miles) as distance_miles,
    sum(departures_scheduled) as departures_scheduled,
    sum(departures_performed) as departures_performed,
    sum(seats) as seats,
    sum(passengers) as passengers,
    sum(asm) as asm,
    sum(rpm) as rpm,
    case
        when sum(seats) > 0 then cast(sum(passengers) as double) / cast(sum(seats) as double)
        else null
    end as load_factor,
    case
        when sum(departures_performed) > 0
        then cast(sum(seats) as double) / cast(sum(departures_performed) as double)
        else null
    end as avg_seats_per_departure
from base
group by 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12
