{{ config(materialized='view') }}

with t100 as (
    select * from {{ ref('stg_bts__t100_segment') }}
),

crosswalk as (
    select * from {{ ref('int_regional_carrier_crosswalk') }}
),

op_meta as (
    select * from {{ ref('seed_carrier_metadata') }}
),

mkt_meta as (
    select * from {{ ref('seed_carrier_metadata') }}
),

origin_metro as (
    select * from {{ ref('seed_metro_areas') }}
),

dest_metro as (
    select * from {{ ref('seed_metro_areas') }}
),

enriched as (
    select
        t.year,
        t.month,
        t.flight_month,
        t.origin,
        coalesce(om.metro_code, t.origin) as origin_metro,
        t.dest,
        coalesce(dm.metro_code, t.dest) as dest_metro,
        t.operating_carrier,
        case
            when coalesce(op.is_regional, false) then
                coalesce(
                    cw.inferred_marketing_carrier,
                    nullif(op.default_mainline_parent, ''),
                    t.operating_carrier
                )
            else t.operating_carrier
        end as marketing_carrier,
        coalesce(op.is_regional, false) as is_regional_operated,
        t.distance_miles,
        t.departures_scheduled,
        t.departures_performed,
        t.seats,
        t.passengers,
        t.seats * t.distance_miles as asm,
        t.passengers * t.distance_miles as rpm
    from t100 t
    left join op_meta op
        on t.operating_carrier = op.carrier_code
    left join crosswalk cw
        on t.year = cw.year
       and t.origin = cw.origin
       and t.dest = cw.dest
       and t.operating_carrier = cw.operating_carrier
    left join origin_metro om
        on t.origin = om.airport_code
    left join dest_metro dm
        on t.dest = dm.airport_code
)

select
    e.*,
    coalesce(mm.carrier_name, e.marketing_carrier) as marketing_carrier_name,
    coalesce(mm.carrier_type, 'Other') as marketing_carrier_type
from enriched e
left join mkt_meta mm
    on e.marketing_carrier = mm.carrier_code
