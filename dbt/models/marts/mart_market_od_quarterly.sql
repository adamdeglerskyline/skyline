{{ config(materialized='table') }}

with db1b as (
    select * from {{ ref('stg_bts__db1b_market') }}
),

origin_metro as (
    select * from {{ ref('seed_metro_areas') }}
),

dest_metro as (
    select * from {{ ref('seed_metro_areas') }}
),

carriers as (
    select * from {{ ref('seed_carrier_metadata') }}
)

select
    d.year,
    d.quarter,
    d.origin,
    coalesce(om.metro_code, d.origin) as origin_metro,
    d.dest,
    coalesce(dm.metro_code, d.dest) as dest_metro,
    d.ticketing_carrier,
    coalesce(c.carrier_name, d.ticketing_carrier) as ticketing_carrier_name,
    coalesce(c.carrier_type, 'Other') as ticketing_carrier_type,
    cast(round(sum(d.estimated_od_passengers), 0) as bigint) as estimated_od_passengers,
    sum(case when d.is_nonstop then d.estimated_od_passengers else 0 end)
        / nullif(sum(d.estimated_od_passengers), 0) as nonstop_passenger_share,
    sum(d.sample_passengers * d.market_fare)
        / nullif(sum(d.sample_passengers), 0) as avg_one_way_fare,
    (
        sum(d.sample_passengers * d.market_fare)
        / nullif(sum(d.sample_passengers * d.market_miles_flown), 0)
    ) * 100.0 as yield_cents_per_rpm,
    avg(d.nonstop_miles) as nonstop_miles
from db1b d
left join origin_metro om
    on d.origin = om.airport_code
left join dest_metro dm
    on d.dest = dm.airport_code
left join carriers c
    on d.ticketing_carrier = c.carrier_code
group by 1, 2, 3, 4, 5, 6, 7, 8, 9
