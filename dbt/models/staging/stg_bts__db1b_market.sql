{{ config(materialized='view') }}

with source as (
    select * from {{ source('bts_raw', 'db1b_market') }}
),

cleaned as (
    select
        cast(year as integer) as year,
        cast(quarter as integer) as quarter,
        upper(trim(origin)) as origin,
        upper(trim(dest)) as dest,
        upper(trim(ticketing_carrier)) as ticketing_carrier,
        upper(trim(operating_carrier)) as operating_carrier,
        cast(passengers as double) as sample_passengers,
        cast(passengers as double) * 10.0 as estimated_od_passengers,
        cast(market_fare as double) as market_fare,
        cast(market_miles_flown as double) as market_miles_flown,
        cast(nonstop_miles as double) as nonstop_miles,
        cast(market_coupons as integer) as market_coupons,
        case when cast(market_coupons as integer) = 1 then true else false end as is_nonstop
    from source
    where cast(dollar_cred as integer) = 1
      and cast(bulk_fare as integer) = 0
      and cast(market_fare as double) between 25.0 and 2500.0
      and cast(passengers as double) > 0
      and cast(market_miles_flown as double) > 0
)

select * from cleaned
