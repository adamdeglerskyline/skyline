# Aviation Data Methodology & Semantic Layer

This document defines the standardized KPI formulas, filtering rules, and domain caveats used across **The Skies The Limit**.

## 1. Core Aviation KPIs

| Metric | Formula | Source | Notes |
| :--- | :--- | :--- | :--- |
| **ASM** (Available Seat Miles) | `seats * distance_miles` | T-100 Segment | Measure of passenger carrying capacity. |
| **RPM** (Revenue Passenger Miles) | `passengers * distance_miles` | T-100 Segment | Measure of passenger traffic carried. |
| **Load Factor** | `passengers / NULLIF(seats, 0)` | T-100 Segment | Expected range `[0, 1.05]` (small >1.0 values can occur from lap infants / reporting quirks). |
| **Average Stage Length** | `SUM(departures_performed * distance_miles) / NULLIF(SUM(departures_performed), 0)` | T-100 Segment | Average flight distance per departure in statute miles. |
| **True O&D Passengers** | `SUM(passengers) * 10` | DB1B Market | DB1B is a 10% ticket sample; multiply by 10 for estimated total market demand. |
| **Average One-Way Fare** | `SUM(passengers * market_fare) / NULLIF(SUM(passengers), 0)` | DB1B Market | Filtered to credible, non-bulk fares (see Section 2). |
| **Yield (¢/RPM)** | `(SUM(passengers * market_fare) / NULLIF(SUM(passengers * market_miles_flown), 0)) * 100` | DB1B Market | Average fare paid per passenger-mile in U.S. cents. |
| **Airport HHI** | $\sum_i (s_i \times 100)^2$ | T-100 Segment | Herfindahl-Hirschman Index (`0–10,000`) based on marketing carrier seat share. `> 2,500` indicates a highly concentrated hub. |

## 2. Critical DOT / BTS Filtering Rules & Gotchas

### DB1B Fare Cleaning
Raw BTS DB1B Market rows contain frequent-flyer award tickets (\$0), bulk/consolidator fares, and data-entry outliers (\$9,999). All fare and yield calculations filter to:
- `dollar_cred = 1` (BTS's own credibility flag)
- `bulk_fare = 0` (exclude bulk fares)
- `market_fare BETWEEN 25 AND 2500` (standard industry one-way domestic bounds)
- `passengers > 0`

### Operating vs. Marketing Carrier Attribution
BTS **T-100** reports the *operating* carrier (`UNIQUE_CARRIER`), not the mainline marketing brand. For example, SkyWest (`OO`) operates regional flights on behalf of United (`UA`), Delta (`DL`), American (`AA`), and Alaska (`AS`).

To prevent mainline hub market share from appearing artificially small, `int_regional_carrier_crosswalk` attributes regional operating carriers to their mainline marketing carrier by cross-referencing **DB1B** (`tk_carrier` vs. `op_carrier`)—and **OTP** (`Marketing_Airline_Network` vs. `Operating_Airline`) in Phase 3—at the `(year, origin, dest, operating_carrier)` grain. Both `marketing_carrier` and `operating_carrier` are preserved in the marts so users can toggle between them.

### Airport-Pair vs. City-Pair (Metro Area) Analysis
Multi-airport metro areas (e.g., `NYC` = `JFK`, `LGA`, `EWR`; `CHI` = `ORD`, `MDW`; `WAS` = `DCA`, `IAD`, `BWI`) are mapped via `seed_metro_areas.csv` so every mart supports both Airport-Pair and City-Pair views.

### Data Lag & Geographic Scope
- **Scope**: Primarily U.S. domestic and U.S.-international flights reported to U.S. DOT.
- **Lag**: T-100 is lagged ~3 months (monthly cadence); DB1B is lagged ~3–4 months (quarterly cadence). All metrics represent **historical actuals**, not future published schedules.
