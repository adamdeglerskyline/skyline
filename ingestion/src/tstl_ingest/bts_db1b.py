"""Convert raw BTS DB1B Market CSV or ZIP archives into partitioned ZSTD Parquet."""

from __future__ import annotations

import argparse
import tempfile
import zipfile
from pathlib import Path

import duckdb


def _extract_csv_if_zip(input_path: Path, tmp_dir: Path) -> Path:
    if input_path.suffix.lower() != ".zip":
        return input_path
    with zipfile.ZipFile(input_path, "r") as zf:
        csv_members = [m for m in zf.namelist() if m.lower().endswith(".csv")]
        if not csv_members:
            raise ValueError(f"No CSV file found inside archive: {input_path}")
        return Path(zf.extract(csv_members[0], path=tmp_dir))


def ingest_db1b_market(input_path: Path, output_dir: Path) -> int:
    """Read a BTS DB1B Market CSV/ZIP and write Hive-partitioned Parquet by year/quarter.

    Returns the total number of rows written.
    """
    output_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp:
        csv_path = _extract_csv_if_zip(input_path, Path(tmp))
        con = duckdb.connect()
        try:
            csv_sql = str(csv_path.resolve()).replace("\\", "/")
            out_sql = str(output_dir.resolve()).replace("\\", "/")

            con.execute(
                f"""
                CREATE OR REPLACE TEMP VIEW raw_db1b AS
                SELECT
                    CAST(Year AS INTEGER) AS year,
                    CAST(Quarter AS INTEGER) AS quarter,
                    UPPER(TRIM(CAST(Origin AS VARCHAR))) AS origin,
                    UPPER(TRIM(CAST(Dest AS VARCHAR))) AS dest,
                    UPPER(TRIM(CAST(TkCarrier AS VARCHAR))) AS ticketing_carrier,
                    UPPER(TRIM(CAST(OpCarrier AS VARCHAR))) AS operating_carrier,
                    CAST(Passengers AS DOUBLE) AS passengers,
                    CAST(MktFare AS DOUBLE) AS market_fare,
                    CAST(MktMilesFlown AS DOUBLE) AS market_miles_flown,
                    CAST(NonStopMiles AS DOUBLE) AS nonstop_miles,
                    CAST(BulkFare AS INTEGER) AS bulk_fare,
                    CAST(DollarCred AS INTEGER) AS dollar_cred,
                    CAST(MktCoupons AS INTEGER) AS market_coupons
                FROM read_csv_auto('{csv_sql}', header=true, ignore_errors=false)
                WHERE Year IS NOT NULL AND Quarter IS NOT NULL
                """
            )
            row_count = con.execute("SELECT COUNT(*) FROM raw_db1b").fetchone()[0]
            con.execute(
                f"""
                COPY raw_db1b
                TO '{out_sql}'
                (
                    FORMAT PARQUET,
                    COMPRESSION ZSTD,
                    PARTITION_BY (year, quarter),
                    OVERWRITE_OR_IGNORE 1
                )
                """
            )
            return int(row_count)
        finally:
            con.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Convert BTS DB1B Market CSV/ZIP to Parquet.")
    parser.add_argument("--input", type=Path, required=True, help="Path to BTS DB1B CSV or ZIP")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("../data/raw/db1b_market"),
        help="Destination directory for Hive-partitioned Parquet output",
    )
    args = parser.parse_args()
    rows = ingest_db1b_market(args.input, args.output_dir)
    print(f"Wrote {rows:,} DB1B Market rows to {args.output_dir}")


if __name__ == "__main__":
    main()
