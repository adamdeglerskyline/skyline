-- Load factor should stay within [0, 1.05] (allows minor lap-infant / reporting edge cases)
select *
from {{ ref('mart_route_monthly_performance') }}
where load_factor < 0 or load_factor > 1.05
