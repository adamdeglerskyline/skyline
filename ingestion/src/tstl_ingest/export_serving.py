"""Export compiled dbt mart tables to Parquet (for S3/DuckDB-WASM) or PostgreSQL (Neon/Supabase)."""

from __future__ import annotations

import argparse
import io
import os
from pathlib import Path

import duckdb

MART_TABLES: tuple[str, ...] = (
    "mart_route_monthly_performance",
    "mart_market_od_quarterly",
    "mart_airport_monthly_summary",
    "mart_airline_network_yoy",
)

POSTGRES_INDEXES: dict[str, list[str]] = {
    "mart_route_monthly_performance": [
        "CREATE INDEX IF NOT EXISTS idx_route_perf_od ON mart_route_monthly_performance (origin, dest, year, month)",
        "CREATE INDEX IF NOT EXISTS idx_route_perf_metro ON mart_route_monthly_performance (origin_metro, dest_metro, year, month)",
        "CREATE INDEX IF NOT EXISTS idx_route_perf_carrier ON mart_route_monthly_performance (marketing_carrier, year, month)",
    ],
    "mart_market_od_quarterly": [
        "CREATE INDEX IF NOT EXISTS idx_od_qtr_pair ON mart_market_od_quarterly (origin, dest, year, quarter)",
        "CREATE INDEX IF NOT EXISTS idx_od_qtr_metro ON mart_market_od_quarterly (origin_metro, dest_metro, year, quarter)",
    ],
    "mart_airport_monthly_summary": [
        "CREATE INDEX IF NOT EXISTS idx_airport_summary ON mart_airport_monthly_summary (airport_code, year, month)",
        "CREATE INDEX IF NOT EXISTS idx_airport_metro ON mart_airport_monthly_summary (metro_code, year, month)",
    ],
    "mart_airline_network_yoy": [
        "CREATE INDEX IF NOT EXISTS idx_network_yoy ON mart_airline_network_yoy (marketing_carrier, year, month, route_status_yoy)",
    ],
}

DUCKDB_TO_PG_TYPE: dict[str, str] = {
    "INTEGER": "INTEGER",
    "BIGINT": "BIGINT",
    "DOUBLE": "DOUBLE PRECISION",
    "BOOLEAN": "BOOLEAN",
    "DATE": "DATE",
    "VARCHAR": "TEXT",
}


def export_marts_to_parquet(
    duckdb_path: Path,
    output_dir: Path,
    schema: str = "main_marts",
) -> dict[str, int]:
    """Export all core mart tables from DuckDB to ZSTD Parquet files."""
    output_dir.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(duckdb_path), read_only=True)
    counts: dict[str, int] = {}
    try:
        for table in MART_TABLES:
            out_file = (output_dir / f"{table}.parquet").resolve()
            out_sql = str(out_file).replace("\\", "/")
            row_count = con.execute(f"SELECT COUNT(*) FROM {schema}.{table}").fetchone()[0]
            con.execute(
                f"COPY {schema}.{table} TO '{out_sql}' (FORMAT PARQUET, COMPRESSION ZSTD)"
            )
            counts[table] = int(row_count)
    finally:
        con.close()
    return counts


def export_marts_to_postgres(
    duckdb_path: Path,
    database_url: str,
    schema: str = "main_marts",
) -> dict[str, int]:
    """Load all core mart tables from DuckDB into PostgreSQL via COPY + serving indexes."""
    import psycopg

    con = duckdb.connect(str(duckdb_path), read_only=True)
    counts: dict[str, int] = {}
    try:
        with psycopg.connect(database_url) as pg_conn:
            with pg_conn.cursor() as cur:
                for table in MART_TABLES:
                    cols = con.execute(f"DESCRIBE {schema}.{table}").fetchall()
                    col_defs = ", ".join(
                        f'"{col_name}" {DUCKDB_TO_PG_TYPE.get(col_type.upper(), "TEXT")}'
                        for col_name, col_type, *_ in cols
                    )
                    cur.execute(f"DROP TABLE IF EXISTS {table}")
                    cur.execute(f"CREATE TABLE {table} ({col_defs})")

                    buf = io.StringIO()
                    rows = con.execute(f"SELECT * FROM {schema}.{table}").fetchall()
                    with cur.copy(f"COPY {table} FROM STDIN") as copy:
                        for row in rows:
                            copy.write_row(row)
                    buf.close()

                    for idx_sql in POSTGRES_INDEXES.get(table, []):
                        cur.execute(idx_sql)
                    counts[table] = len(rows)
            pg_conn.commit()
    finally:
        con.close()
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Export dbt mart tables to the serving layer.")
    parser.add_argument(
        "--duckdb-path",
        type=Path,
        default=Path("../data/warehouse.duckdb"),
        help="Path to local DuckDB warehouse",
    )
    parser.add_argument(
        "--target",
        choices=("parquet", "postgres"),
        default="parquet",
        help="Serving export target",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("../data/serving"),
        help="Output directory when --target=parquet",
    )
    parser.add_argument(
        "--database-url",
        type=str,
        default=os.environ.get("DATABASE_URL", ""),
        help="PostgreSQL connection string when --target=postgres",
    )
    args = parser.parse_args()

    if args.target == "parquet":
        counts = export_marts_to_parquet(args.duckdb_path, args.output_dir)
        for tbl, cnt in counts.items():
            print(f"Exported {tbl}: {cnt:,} rows -> {args.output_dir / f'{tbl}.parquet'}")
    else:
        if not args.database_url:
            raise ValueError("--database-url or DATABASE_URL environment variable is required.")
        counts = export_marts_to_postgres(args.duckdb_path, args.database_url)
        for tbl, cnt in counts.items():
            print(f"Loaded {tbl}: {cnt:,} rows -> PostgreSQL")


if __name__ == "__main__":
    main()
