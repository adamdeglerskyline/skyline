"""Phase 0 local DuckDB explorer & reconciliation script for BTS T-100 and DB1B data."""

from __future__ import annotations

import argparse
from pathlib import Path

import duckdb


def explore_airport(data_dir: Path, airport: str, year: int | None = None) -> None:
    """Print capacity, load factor, regional attribution, and DB1B fare summary for an airport."""
    airport = airport.upper().strip()
    t100_glob = str((data_dir / "t100_segment").resolve()).replace("\\", "/") + "/**/*.parquet"
    db1b_glob = str((data_dir / "db1b_market").resolve()).replace("\\", "/") + "/**/*.parquet"

    con = duckdb.connect()
    try:
        t100_year_filter = f"AND t.year = {int(year)}" if year else ""
        db1b_year_filter = f"AND year = {int(year)}" if year else ""

        print(f"\n=== Airport Deep-Dive: {airport} (Year: {year or 'All'}) ===")

        carrier_summary = con.execute(
            f"""
            WITH db1b_map AS (
                SELECT
                    year,
                    origin,
                    dest,
                    operating_carrier,
                    arg_max(ticketing_carrier, total_pax) AS inferred_marketing_carrier
                FROM (
                    SELECT
                        year, origin, dest, operating_carrier, ticketing_carrier,
                        SUM(passengers) AS total_pax
                    FROM read_parquet('{db1b_glob}', hive_partitioning=true)
                    WHERE dollar_cred = 1 AND bulk_fare = 0
                    GROUP BY 1, 2, 3, 4, 5
                )
                GROUP BY 1, 2, 3, 4
            ),
            t100_enriched AS (
                SELECT
                    t.year,
                    t.month,
                    COALESCE(m.inferred_marketing_carrier, t.operating_carrier) AS marketing_carrier,
                    t.operating_carrier,
                    t.origin,
                    t.dest,
                    t.seats,
                    t.passengers,
                    t.distance_miles
                FROM read_parquet('{t100_glob}', hive_partitioning=true) t
                LEFT JOIN db1b_map m
                    ON t.year = m.year
                    AND t.origin = m.origin
                    AND t.dest = m.dest
                    AND t.operating_carrier = m.operating_carrier
                WHERE t.origin = '{airport}' AND t.seats > 0 {t100_year_filter}
            ),
            totals AS (
                SELECT SUM(seats) AS airport_seats FROM t100_enriched
            )
            SELECT
                e.marketing_carrier,
                SUM(e.seats) AS seats,
                SUM(e.passengers) AS passengers,
                ROUND(100.0 * SUM(e.passengers) / NULLIF(SUM(e.seats), 0), 1) AS load_factor_pct,
                ROUND(100.0 * SUM(e.seats) / NULLIF(t.airport_seats, 0), 1) AS seat_share_pct
            FROM t100_enriched e
            CROSS JOIN totals t
            GROUP BY e.marketing_carrier, t.airport_seats
            ORDER BY seats DESC
            """
        ).fetchall()

        print("\nCarrier Seat Share & Load Factor (Regional Flights Attributed to Mainline):")
        print(f"{'Carrier':<10} {'Seats':>12} {'Passengers':>12} {'Load Factor':>12} {'Seat Share':>12}")
        hhi = 0.0
        for carrier, seats, pax, lf, share in carrier_summary:
            hhi += float(share or 0.0) ** 2
            print(f"{carrier:<10} {seats:>12,} {pax:>12,} {lf:>11.1f}% {share:>11.1f}%")
        print(f"\nEstimated Airport HHI (0-10,000): {hhi:,.0f}")

        route_fares = con.execute(
            f"""
            SELECT
                dest,
                CAST(ROUND(SUM(passengers) * 10, 0) AS BIGINT) AS est_od_passengers,
                ROUND(SUM(passengers * market_fare) / NULLIF(SUM(passengers), 0), 2) AS avg_one_way_fare,
                ROUND(100.0 * SUM(passengers * market_fare) / NULLIF(SUM(passengers * market_miles_flown), 0), 2) AS yield_cents
            FROM read_parquet('{db1b_glob}', hive_partitioning=true)
            WHERE origin = '{airport}'
              AND dollar_cred = 1
              AND bulk_fare = 0
              AND market_fare BETWEEN 25 AND 2500
              AND passengers > 0
              {db1b_year_filter}
            GROUP BY dest
            ORDER BY est_od_passengers DESC
            LIMIT 10
            """
        ).fetchall()

        print("\nTop O&D Destinations by DB1B Estimated Demand (Cleaned Fares):")
        print(f"{'Dest':<8} {'Est O&D Pax':>14} {'Avg Fare ($)':>14} {'Yield (c/RPM)':>14}")
        for dest, est_pax, avg_fare, yield_c in route_fares:
            print(f"{dest:<8} {est_pax:>14,} {avg_fare:>14.2f} {yield_c:>14.2f}")
    finally:
        con.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Explore BTS Parquet data locally with DuckDB.")
    parser.add_argument("--data-dir", type=Path, default=Path("../data/raw"))
    parser.add_argument("--airport", type=str, default="DEN", help="3-letter IATA airport code")
    parser.add_argument("--year", type=int, default=2024, help="Year to filter (optional)")
    args = parser.parse_args()
    explore_airport(args.data_dir, args.airport, args.year)


if __name__ == "__main__":
    main()
