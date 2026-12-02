# The Skies The Limit

An open-source, interactive U.S. aviation analytics platform built on public Department of Transportation (DOT / BTS) data—democratizing airline capacity, load factors, O&D fares, market share, and network strategy insights.

## Architecture Overview

- **Sources**: BTS TranStats (`T-100`, `DB1B`, `OTP`, `Form 41`), OurAirports, U.S. Census/BEA, FAA Registry.
- **Local Dev / Phase 0**: Python (`uv`) + DuckDB + `dbt-duckdb` (\$0 cloud spend, sub-second iteration).
- **Production Warehouse (Phase 1)**: AWS S3 (partitioned Parquet) + AWS Glue + AWS Athena (Apache Iceberg) + `dbt-athena`, provisioned via Terraform with FinOps guardrails (5 GB/query scan limit, \$10/month budget alert).
- **Serving Layer**: PostgreSQL (Neon/Supabase) holding pre-aggregated `mart_` tables.
- **Web App (Phase 2+)**: Next.js (TypeScript) + MapLibre GL / Deck.gl + Apache ECharts.

## Repository Structure

```text
.
├── docs/          # Aviation methodology, KPI formulas, and domain caveats
├── ingestion/     # Python (uv) extractors, Parquet converters, and DuckDB explorer
├── dbt/           # Analytics engineering models (staging -> intermediate -> marts) & seeds
├── infra/         # Phase 1: Terraform IaC (S3, Glue, Athena, IAM, Budgets)
└── web/           # Phase 2: Next.js interactive web application
```

## Quickstart (Phase 0: Local DuckDB Pipeline)

### 1. Install Python dependencies
```powershell
cd ingestion
uv sync
```

### 2. Generate synthetic sample data (instant offline verification) OR ingest real BTS files
```powershell
# Generate realistic sample T-100 & DB1B Parquet files locally
uv run python -m tstl_ingest.sample_data --output-dir ../data/raw

# Explore & reconcile metrics for any benchmark airport (e.g., DEN, ORD, JFK)
uv run python -m tstl_ingest.explore --data-dir ../data/raw --airport DEN
```

To ingest real BTS CSV/ZIP downloads from [BTS TranStats](https://www.transtats.bts.gov/):
```powershell
uv run python -m tstl_ingest.bts_t100 --input path/to/T_T100_SEGMENT_ALL_CARRIER.zip --output-dir ../data/raw/t100_segment
uv run python -m tstl_ingest.bts_db1b --input path/to/Origin_and_Destination_Survey_DB1BMarket.zip --output-dir ../data/raw/db1b_market
```

### 3. Run the `dbt` models & tests locally on DuckDB
```powershell
cd ../dbt
uv run --project ../ingestion dbt seed --profiles-dir .
uv run --project ../ingestion dbt build --profiles-dir .
```

## Documentation
- [Aviation Methodology & KPI Definitions](docs/methodology.md)
