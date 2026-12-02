-- Verify DB1B cleaning rules removed $0 awards, $9,999 errors, and bulk fares
select *
from {{ ref('mart_market_od_quarterly') }}
where avg_one_way_fare < 25.0 or avg_one_way_fare > 2500.0
