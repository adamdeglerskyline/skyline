"""Unit tests for BTS CSV/ZIP -> Parquet ingestion and sample generation."""

from __future__ import annotations

import zipfile
from pathlib import Path

import duckdb

from tstl_ingest.bts_db1b import ingest_db1b_market
from tstl_ingest.bts_t100 import ingest_t100_segment
from tstl_ingest.export_serving import MART_TABLES, export_marts_to_parquet
from tstl_ingest.s3_sync import sync_parquet_to_s3
from tstl_ingest.sample_data import generate_sample_data


def test_ingest_t100_segment_from_zip(tmp_path: Path) -> None:
    csv_content = (
        "YEAR,MONTH,UNIQUE_CARRIER,ORIGIN,DEST,DISTANCE,DEPARTURES_SCHEDULED,"
        "DEPARTURES_PERFORMED,SEATS,PASSENGERS,AIRCRAFT_TYPE,CLASS\n"
        "2024,1,UA,DEN,ORD,888,310,305,52000,44200,614,F\n"
        "2024,2,OO,DEN,SLC,391,120,118,8968,7200,673,F\n"
    )
    zip_path = tmp_path / "t100_sample.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("T_T100_SEGMENT_ALL_CARRIER.csv", csv_content)

    out_dir = tmp_path / "parquet_t100"
    rows = ingest_t100_segment(zip_path, out_dir)
    assert rows == 2
    assert (out_dir / "year=2024" / "month=1").exists()
    assert (out_dir / "year=2024" / "month=2").exists()

    con = duckdb.connect()
    glob_path = str(out_dir.resolve()).replace("\\", "/") + "/**/*.parquet"
    res = con.execute(
        f"SELECT operating_carrier, origin, dest, seats, passengers "
        f"FROM read_parquet('{glob_path}', hive_partitioning=true) ORDER BY month"
    ).fetchall()
    con.close()
    assert res == [("UA", "DEN", "ORD", 52000, 44200), ("OO", "DEN", "SLC", 8968, 7200)]


def test_ingest_db1b_market_from_csv(tmp_path: Path) -> None:
    csv_content = (
        "Year,Quarter,Origin,Dest,TkCarrier,OpCarrier,Passengers,MktFare,"
        "MktMilesFlown,NonStopMiles,BulkFare,DollarCred,MktCoupons\n"
        "2024,1,DEN,ORD,UA,UA,150,215.50,888,888,0,1,1\n"
        "2024,1,DEN,ORD,UA,UA,10,0.00,888,888,0,1,1\n"
    )
    csv_path = tmp_path / "db1b_sample.csv"
    csv_path.write_text(csv_content, encoding="utf-8")

    out_dir = tmp_path / "parquet_db1b"
    rows = ingest_db1b_market(csv_path, out_dir)
    assert rows == 2
    assert (out_dir / "year=2024" / "quarter=1").exists()


def test_generate_sample_data_creates_both_datasets(tmp_path: Path) -> None:
    counts = generate_sample_data(tmp_path)
    assert counts["t100_rows"] > 1000
    assert counts["db1b_rows"] > 1000
    assert (tmp_path / "t100_segment" / "year=2024" / "month=1").exists()
    assert (tmp_path / "db1b_market" / "year=2024" / "quarter=1").exists()


def test_s3_sync_dry_run_preserves_hive_partitions(tmp_path: Path) -> None:
    part_dir = tmp_path / "t100_segment" / "year=2024" / "month=1"
    part_dir.mkdir(parents=True)
    (part_dir / "data_0.parquet").write_bytes(b"PAR1")

    uris = sync_parquet_to_s3(
        tmp_path / "t100_segment",
        bucket="raw-us-east-1-skyline",
        prefix="t100_segment",
        dry_run=True,
    )
    assert uris == ["s3://raw-us-east-1-skyline/t100_segment/year=2024/month=1/data_0.parquet"]


def test_export_marts_to_parquet(tmp_path: Path) -> None:
    db_path = tmp_path / "test.duckdb"
    con = duckdb.connect(str(db_path))
    con.execute("CREATE SCHEMA main_marts")
    for tbl in MART_TABLES:
        con.execute(f"CREATE TABLE main_marts.{tbl} AS SELECT 2024 AS year, 1 AS val")
    con.close()

    out_dir = tmp_path / "serving"
    counts = export_marts_to_parquet(db_path, out_dir)
    assert all(counts[t] == 1 for t in MART_TABLES)
    assert all((out_dir / f"{t}.parquet").exists() for t in MART_TABLES)
