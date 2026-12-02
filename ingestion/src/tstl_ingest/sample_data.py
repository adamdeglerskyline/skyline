"""Generate realistic, deterministic sample BTS T-100 & DB1B Parquet datasets for Phase 0."""

from __future__ import annotations

import argparse
import csv
import random
import tempfile
from pathlib import Path

import duckdb

# (origin, dest, distance_miles, operating_carrier, marketing_carrier, base_seats_per_month, base_lf, base_fare)
SAMPLE_ROUTES: list[tuple[str, str, float, str, str, int, float, float]] = [
    # DEN Hub (United + SkyWest United Express + Southwest + Frontier)
    ("DEN", "ORD", 888.0, "UA", "UA", 62000, 0.86, 215.0),
    ("DEN", "ORD", 888.0, "WN", "WN", 28000, 0.82, 185.0),
    ("DEN", "LAX", 862.0, "UA", "UA", 58000, 0.87, 195.0),
    ("DEN", "LAX", 862.0, "WN", "WN", 42000, 0.84, 165.0),
    ("DEN", "LAX", 862.0, "F9", "F9", 24000, 0.81, 105.0),
    ("DEN", "SFO", 967.0, "UA", "UA", 54000, 0.85, 225.0),
    ("DEN", "SEA", 1024.0, "UA", "UA", 38000, 0.84, 210.0),
    ("DEN", "SEA", 1024.0, "AS", "AS", 22000, 0.83, 198.0),
    ("DEN", "LAS", 628.0, "WN", "WN", 48000, 0.86, 135.0),
    ("DEN", "LAS", 628.0, "F9", "F9", 30000, 0.83, 88.0),
    ("DEN", "SLC", 391.0, "OO", "UA", 18000, 0.80, 175.0),  # SkyWest for United
    ("DEN", "SLC", 391.0, "DL", "DL", 26000, 0.85, 190.0),
    ("DEN", "ATL", 1199.0, "DL", "DL", 52000, 0.88, 240.0),
    ("DEN", "ATL", 1199.0, "UA", "UA", 29000, 0.84, 225.0),
    ("DEN", "JFK", 1626.0, "DL", "DL", 24000, 0.86, 295.0),
    ("DEN", "JFK", 1626.0, "B6", "B6", 15000, 0.82, 245.0),
    ("DEN", "EWR", 1605.0, "UA", "UA", 46000, 0.88, 310.0),
    ("DEN", "MCO", 1546.0, "UA", "UA", 34000, 0.89, 230.0),
    ("DEN", "MCO", 1546.0, "F9", "F9", 26000, 0.84, 118.0),
    # Transcon & Other Major Hubs
    ("JFK", "LAX", 2475.0, "DL", "DL", 68000, 0.87, 410.0),
    ("JFK", "LAX", 2475.0, "AA", "AA", 64000, 0.85, 395.0),
    ("JFK", "LAX", 2475.0, "B6", "B6", 55000, 0.84, 340.0),
    ("EWR", "LAX", 2454.0, "UA", "UA", 66000, 0.88, 405.0),
    ("ORD", "LAX", 1744.0, "UA", "UA", 58000, 0.86, 285.0),
    ("ORD", "LAX", 1744.0, "AA", "AA", 52000, 0.84, 275.0),
    ("ORD", "LGA", 733.0, "UA", "UA", 49000, 0.83, 235.0),
    ("ORD", "LGA", 733.0, "AA", "AA", 47000, 0.82, 230.0),
    ("ORD", "LGA", 733.0, "YX", "AA", 16000, 0.79, 225.0),  # Republic for American
    ("ATL", "MCO", 404.0, "DL", "DL", 72000, 0.89, 165.0),
    ("ATL", "MCO", 404.0, "NK", "NK", 22000, 0.82, 79.0),
    ("ATL", "RDU", 356.0, "OO", "DL", 20000, 0.81, 185.0),  # SkyWest for Delta
    ("DFW", "LAX", 1235.0, "AA", "AA", 74000, 0.87, 255.0),
    ("SFO", "SEA", 679.0, "AS", "AS", 48000, 0.84, 165.0),
    ("SFO", "SEA", 679.0, "UA", "UA", 44000, 0.85, 175.0),
]

# Seasonality multiplier by month (1-12)
MONTH_SEASONALITY = {
    1: 0.86,
    2: 0.84,
    3: 0.98,
    4: 0.96,
    5: 1.03,
    6: 1.12,
    7: 1.16,
    8: 1.10,
    9: 0.97,
    10: 1.01,
    11: 0.95,
    12: 1.04,
}


def generate_sample_data(output_dir: Path, years: tuple[int, ...] = (2023, 2024)) -> dict[str, int]:
    """Generate sample T-100 Segment and DB1B Market Hive-partitioned Parquet files."""
    rng = random.Random(42)
    t100_rows: list[tuple] = []
    db1b_rows: list[tuple] = []

    for year in years:
        yoy_growth = 1.0 if year == 2023 else 1.07
        for origin, dest, dist, op_carrier, mkt_carrier, base_seats, base_lf, base_fare in SAMPLE_ROUTES:
            # Simulate a 2024 route exit (NK exits ATL-MCO in 2024) and growth (F9 grows DEN-MCO)
            if year == 2024 and origin == "ATL" and dest == "MCO" and op_carrier == "NK":
                continue

            route_growth = yoy_growth
            if year == 2024 and op_carrier == "F9" and origin == "DEN" and dest == "MCO":
                route_growth = 1.28

            # Generate bidirectional segments
            for seg_orig, seg_dest in ((origin, dest), (dest, origin)):
                for month in range(1, 13):
                    season = MONTH_SEASONALITY[month]
                    seats = int(base_seats * season * route_growth * rng.uniform(0.96, 1.04))
                    avg_gauge = 76 if op_carrier in {"OO", "YX"} else 172
                    deps_perf = max(1, round(seats / avg_gauge))
                    deps_sched = deps_perf + rng.randint(0, max(1, deps_perf // 40))
                    lf = min(0.97, max(0.62, base_lf * rng.uniform(0.95, 1.05)))
                    pax = int(seats * lf)
                    aircraft_type = "673" if op_carrier in {"OO", "YX"} else "614"

                    t100_rows.append(
                        (
                            year,
                            month,
                            op_carrier,
                            seg_orig,
                            seg_dest,
                            dist,
                            deps_sched,
                            deps_perf,
                            seats,
                            pax,
                            aircraft_type,
                            "F",
                        )
                    )

                # Quarterly DB1B Market rows (10% sample of O&D demand + intentional outliers)
                for quarter in range(1, 5):
                    # Normal credible nonstop & 1-stop market records
                    for coupons in (1, 2):
                        share = 0.78 if coupons == 1 else 0.22
                        sample_pax = max(10.0, round((base_seats * 3 * base_lf * share * route_growth) / 10.0 * 0.6))
                        fare = round(base_fare * (1.0 if coupons == 1 else 0.92) * rng.uniform(0.92, 1.08), 2)
                        miles_flown = dist if coupons == 1 else round(dist * 1.18, 1)
                        db1b_rows.append(
                            (
                                year,
                                quarter,
                                seg_orig,
                                seg_dest,
                                mkt_carrier,
                                op_carrier,
                                sample_pax,
                                fare,
                                miles_flown,
                                dist,
                                0,  # bulk_fare
                                1,  # dollar_cred
                                coupons,
                            )
                        )

                    # Intentional outlier rows to test dbt cleaning rules
                    db1b_rows.append((year, quarter, seg_orig, seg_dest, mkt_carrier, op_carrier, 25.0, 0.0, dist, dist, 0, 1, 1))
                    db1b_rows.append((year, quarter, seg_orig, seg_dest, mkt_carrier, op_carrier, 5.0, 9999.0, dist, dist, 0, 0, 1))
                    db1b_rows.append((year, quarter, seg_orig, seg_dest, mkt_carrier, op_carrier, 15.0, 140.0, dist, dist, 1, 1, 1))

        # Simulate a 2024 brand-new route entry: F9 enters DEN <-> SEA
        if year == 2024:
            for seg_orig, seg_dest in (("DEN", "SEA"), ("SEA", "DEN")):
                for month in range(1, 13):
                    seats = int(18000 * MONTH_SEASONALITY[month])
                    pax = int(seats * 0.81)
                    t100_rows.append((2024, month, "F9", seg_orig, seg_dest, 1024.0, 102, 100, seats, pax, "699", "F"))
                for quarter in range(1, 5):
                    db1b_rows.append((2024, quarter, seg_orig, seg_dest, "F9", "F9", 2200.0, 112.0, 1024.0, 1024.0, 0, 1, 1))

    t100_dir = output_dir / "t100_segment"
    db1b_dir = output_dir / "db1b_market"
    t100_dir.mkdir(parents=True, exist_ok=True)
    db1b_dir.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            t100_csv = tmp_dir / "t100.csv"
            with t100_csv.open("w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(
                    [
                        "year",
                        "month",
                        "operating_carrier",
                        "origin",
                        "dest",
                        "distance_miles",
                        "departures_scheduled",
                        "departures_performed",
                        "seats",
                        "passengers",
                        "aircraft_type",
                        "service_class",
                    ]
                )
                writer.writerows(t100_rows)

            t100_csv_sql = str(t100_csv.resolve()).replace("\\", "/")
            t100_sql = str(t100_dir.resolve()).replace("\\", "/")
            con.execute(
                f"""
                COPY (
                    SELECT
                        CAST(year AS INTEGER) AS year,
                        CAST(month AS INTEGER) AS month,
                        CAST(operating_carrier AS VARCHAR) AS operating_carrier,
                        CAST(origin AS VARCHAR) AS origin,
                        CAST(dest AS VARCHAR) AS dest,
                        CAST(distance_miles AS DOUBLE) AS distance_miles,
                        CAST(departures_scheduled AS BIGINT) AS departures_scheduled,
                        CAST(departures_performed AS BIGINT) AS departures_performed,
                        CAST(seats AS BIGINT) AS seats,
                        CAST(passengers AS BIGINT) AS passengers,
                        CAST(aircraft_type AS VARCHAR) AS aircraft_type,
                        CAST(service_class AS VARCHAR) AS service_class
                    FROM read_csv_auto('{t100_csv_sql}', header=true)
                )
                TO '{t100_sql}'
                (FORMAT PARQUET, COMPRESSION ZSTD, PARTITION_BY (year, month), OVERWRITE_OR_IGNORE 1)
                """
            )

            db1b_csv = tmp_dir / "db1b.csv"
            with db1b_csv.open("w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(
                    [
                        "year",
                        "quarter",
                        "origin",
                        "dest",
                        "ticketing_carrier",
                        "operating_carrier",
                        "passengers",
                        "market_fare",
                        "market_miles_flown",
                        "nonstop_miles",
                        "bulk_fare",
                        "dollar_cred",
                        "market_coupons",
                    ]
                )
                writer.writerows(db1b_rows)

            db1b_csv_sql = str(db1b_csv.resolve()).replace("\\", "/")
            db1b_sql = str(db1b_dir.resolve()).replace("\\", "/")
            con.execute(
                f"""
                COPY (
                    SELECT
                        CAST(year AS INTEGER) AS year,
                        CAST(quarter AS INTEGER) AS quarter,
                        CAST(origin AS VARCHAR) AS origin,
                        CAST(dest AS VARCHAR) AS dest,
                        CAST(ticketing_carrier AS VARCHAR) AS ticketing_carrier,
                        CAST(operating_carrier AS VARCHAR) AS operating_carrier,
                        CAST(passengers AS DOUBLE) AS passengers,
                        CAST(market_fare AS DOUBLE) AS market_fare,
                        CAST(market_miles_flown AS DOUBLE) AS market_miles_flown,
                        CAST(nonstop_miles AS DOUBLE) AS nonstop_miles,
                        CAST(bulk_fare AS INTEGER) AS bulk_fare,
                        CAST(dollar_cred AS INTEGER) AS dollar_cred,
                        CAST(market_coupons AS INTEGER) AS market_coupons
                    FROM read_csv_auto('{db1b_csv_sql}', header=true)
                )
                TO '{db1b_sql}'
                (FORMAT PARQUET, COMPRESSION ZSTD, PARTITION_BY (year, quarter), OVERWRITE_OR_IGNORE 1)
                """
            )
    finally:
        con.close()

    return {"t100_rows": len(t100_rows), "db1b_rows": len(db1b_rows)}


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate sample BTS T-100 and DB1B Parquet files.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("../data/raw"),
        help="Base directory for raw Parquet datasets",
    )
    args = parser.parse_args()
    counts = generate_sample_data(args.output_dir)
    print(
        f"Generated {counts['t100_rows']:,} T-100 rows and {counts['db1b_rows']:,} DB1B rows in {args.output_dir}"
    )


if __name__ == "__main__":
    main()
