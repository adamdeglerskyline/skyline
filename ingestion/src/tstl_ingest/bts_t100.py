"""Convert raw BTS T-100 Segment CSV or ZIP archives into partitioned ZSTD Parquet."""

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
        extracted = Path(zf.extract(csv_members[0], path=tmp_dir))
        return extracted


def ingest_t100_segment(input_path: Path, output_dir: Path) -> int:
    """Read a BTS T-100 Segment CSV/ZIP and write Hive-partitioned Parquet by year/month.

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
                CREATE OR REPLACE TEMP VIEW raw_t100 AS
                SELECT
                    CAST(YEAR AS INTEGER) AS year,
                    CAST(MONTH AS INTEGER) AS month,
                    UPPER(TRIM(CAST(UNIQUE_CARRIER AS VARCHAR))) AS operating_carrier,
                    UPPER(TRIM(CAST(ORIGIN AS VARCHAR))) AS origin,
                    UPPER(TRIM(CAST(DEST AS VARCHAR))) AS dest,
                    CAST(DISTANCE AS DOUBLE) AS distance_miles,
                    CAST(DEPARTURES_SCHEDULED AS BIGINT) AS departures_scheduled,
                    CAST(DEPARTURES_PERFORMED AS BIGINT) AS departures_performed,
                    CAST(SEATS AS BIGINT) AS seats,
                    CAST(PASSENGERS AS BIGINT) AS passengers,
                    CAST(AIRCRAFT_TYPE AS VARCHAR) AS aircraft_type,
                    UPPER(TRIM(CAST(CLASS AS VARCHAR))) AS service_class
                FROM read_csv_auto('{csv_sql}', header=true, ignore_errors=false)
                WHERE YEAR IS NOT NULL AND MONTH IS NOT NULL
                """
            )
            row_count = con.execute("SELECT COUNT(*) FROM raw_t100").fetchone()[0]
            con.execute(
                f"""
                COPY raw_t100
                TO '{out_sql}'
                (
                    FORMAT PARQUET,
                    COMPRESSION ZSTD,
                    PARTITION_BY (year, month),
                    OVERWRITE_OR_IGNORE 1
                )
                """
            )
            return int(row_count)
        finally:
            con.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Convert BTS T-100 Segment CSV/ZIP to Parquet.")
    parser.add_argument("--input", type=Path, required=True, help="Path to BTS T-100 CSV or ZIP")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("../data/raw/t100_segment"),
        help="Destination directory for Hive-partitioned Parquet output",
    )
    args = parser.parse_args()
    rows = ingest_t100_segment(args.input, args.output_dir)
    print(f"Wrote {rows:,} T-100 Segment rows to {args.output_dir}")


if __name__ == "__main__":
    main()
