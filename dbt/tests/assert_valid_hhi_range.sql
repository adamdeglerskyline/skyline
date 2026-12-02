-- Herfindahl-Hirschman Index must lie strictly within (0, 10000.01]
select *
from {{ ref('mart_airport_monthly_summary') }}
where airport_hhi <= 0 or airport_hhi > 10000.01
