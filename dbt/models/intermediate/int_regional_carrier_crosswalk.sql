{{ config(materialized='view') }}

/*
  Infers the mainline marketing carrier for regional operating carriers (e.g., OO, YX)
  by cross-referencing BTS DB1B ticketing vs. operating carrier counts at the
  (year, origin, dest, operating_carrier) grain. Uses standard ANSI window functions
  for full DuckDB <-> AWS Athena portability.
*/

with db1b_pairs as (
    select
        year,
        origin,
        dest,
        operating_carrier,
        ticketing_carrier,
        sum(sample_passengers) as total_sample_passengers
    from {{ ref('stg_bts__db1b_market') }}
    where ticketing_carrier is not null
      and operating_carrier is not null
    group by 1, 2, 3, 4, 5
),

ranked as (
    select
        year,
        origin,
        dest,
        operating_carrier,
        ticketing_carrier as inferred_marketing_carrier,
        row_number() over (
            partition by year, origin, dest, operating_carrier
            order by total_sample_passengers desc, ticketing_carrier asc
        ) as rn
    from db1b_pairs
)

select
    year,
    origin,
    dest,
    operating_carrier,
    inferred_marketing_carrier
from ranked
where rn = 1
