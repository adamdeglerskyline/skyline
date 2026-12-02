{{ config(materialized='view') }}

with source as (
    select * from {{ source('bts_raw', 't100_segment') }}
),

cleaned as (
    select
        cast(year as integer) as year,
        cast(month as integer) as month,
        make_date(cast(year as integer), cast(month as integer), 1) as flight_month,
        upper(trim(operating_carrier)) as operating_carrier,
        upper(trim(origin)) as origin,
        upper(trim(dest)) as dest,
        cast(distance_miles as double) as distance_miles,
        cast(departures_scheduled as bigint) as departures_scheduled,
        cast(departures_performed as bigint) as departures_performed,
        cast(seats as bigint) as seats,
        cast(passengers as bigint) as passengers,
        trim(cast(aircraft_type as varchar)) as aircraft_type,
        upper(trim(service_class)) as service_class
    from source
    where seats > 0
      and departures_performed > 0
      and service_class in ('F', 'L') -- Scheduled & non-scheduled passenger service
)

select * from cleaned
