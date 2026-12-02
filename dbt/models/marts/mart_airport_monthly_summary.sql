{{ config(materialized='table') }}

with base as (
    select * from {{ ref('int_t100_enriched') }}
),

roles as (
    select * from {{ ref('seed_airport_roles') }}
),

airport_carrier_monthly as (
    select
        year,
        month,
        flight_month,
        origin as airport_code,
        origin_metro as metro_code,
        marketing_carrier,
        marketing_carrier_name,
        marketing_carrier_type,
        count(distinct dest) as destinations_served,
        sum(departures_performed) as departures_performed,
        sum(seats) as seats,
        sum(passengers) as passengers,
        sum(asm) as asm,
        sum(rpm) as rpm,
        sum(departures_performed * distance_miles)
            / nullif(sum(departures_performed), 0) as avg_stage_length
    from base
    group by 1, 2, 3, 4, 5, 6, 7, 8
),

airport_totals as (
    select
        year,
        month,
        airport_code,
        sum(seats) as total_airport_seats,
        sum(passengers) as total_airport_passengers
    from airport_carrier_monthly
    group by 1, 2, 3
),

with_shares as (
    select
        m.*,
        t.total_airport_seats,
        cast(m.seats as double) / nullif(cast(t.total_airport_seats as double), 0) as seat_share,
        cast(m.passengers as double) / nullif(cast(m.seats as double), 0) as load_factor
    from airport_carrier_monthly m
    inner join airport_totals t
        on m.year = t.year
       and m.month = t.month
       and m.airport_code = t.airport_code
),

hhi_by_airport as (
    select
        year,
        month,
        airport_code,
        sum(power(seat_share * 100.0, 2)) as airport_hhi
    from with_shares
    group by 1, 2, 3
)

select
    s.year,
    s.month,
    s.flight_month,
    s.airport_code,
    s.metro_code,
    s.marketing_carrier,
    s.marketing_carrier_name,
    s.marketing_carrier_type,
    coalesce(r.airport_role, 'Outstation') as airport_role,
    s.destinations_served,
    s.departures_performed,
    s.seats,
    s.passengers,
    s.asm,
    s.rpm,
    s.load_factor,
    s.avg_stage_length,
    s.seat_share,
    h.airport_hhi
from with_shares s
inner join hhi_by_airport h
    on s.year = h.year
   and s.month = h.month
   and s.airport_code = h.airport_code
left join roles r
    on s.airport_code = r.airport_code
   and s.marketing_carrier = r.carrier_code
