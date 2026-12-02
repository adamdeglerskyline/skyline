{{ config(materialized='table') }}

with route_monthly as (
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
        sum(seats) as seats,
        sum(passengers) as passengers,
        sum(departures_performed) as departures_performed
    from {{ ref('mart_route_monthly_performance') }}
    group by 1, 2, 3, 4, 5, 6, 7, 8, 9, 10
),

prior_year as (
    select
        year + 1 as comparison_year,
        month,
        origin,
        dest,
        marketing_carrier,
        seats as prior_year_seats,
        passengers as prior_year_passengers,
        departures_performed as prior_year_departures
    from route_monthly
),

combined as (
    select
        coalesce(c.year, p.comparison_year) as year,
        coalesce(c.month, p.month) as month,
        coalesce(c.origin, p.origin) as origin,
        coalesce(c.dest, p.dest) as dest,
        coalesce(c.marketing_carrier, p.marketing_carrier) as marketing_carrier,
        coalesce(c.seats, 0) as current_seats,
        coalesce(p.prior_year_seats, 0) as prior_year_seats,
        coalesce(c.passengers, 0) as current_passengers,
        coalesce(p.prior_year_passengers, 0) as prior_year_passengers,
        coalesce(c.departures_performed, 0) as current_departures,
        coalesce(p.prior_year_departures, 0) as prior_year_departures
    from route_monthly c
    full outer join prior_year p
        on c.year = p.comparison_year
       and c.month = p.month
       and c.origin = p.origin
       and c.dest = p.dest
       and c.marketing_carrier = p.marketing_carrier
    where coalesce(c.year, p.comparison_year) <= (select max(year) from route_monthly)
      and coalesce(c.year, p.comparison_year) > (select min(year) from route_monthly)
)

select
    year,
    month,
    origin,
    dest,
    marketing_carrier,
    current_seats,
    prior_year_seats,
    current_seats - prior_year_seats as seat_change_yoy,
    case
        when prior_year_seats > 0
        then cast(current_seats - prior_year_seats as double) / cast(prior_year_seats as double)
        else null
    end as seat_growth_pct_yoy,
    current_passengers,
    prior_year_passengers,
    case
        when prior_year_seats = 0 and current_seats > 0 then 'Added'
        when current_seats = 0 and prior_year_seats > 0 then 'Cut'
        when current_seats > prior_year_seats * 1.05 then 'Grown'
        when current_seats < prior_year_seats * 0.95 then 'Shrunk'
        else 'Flat'
    end as route_status_yoy
from combined
