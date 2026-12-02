# Reference the three existing S3 buckets created in your AWS account
data "aws_s3_bucket" "raw" {
  bucket = var.raw_bucket_name
}

data "aws_s3_bucket" "athena_results" {
  bucket = var.athena_results_bucket_name
}

data "aws_s3_bucket" "iceberg_warehouse" {
  bucket = var.iceberg_warehouse_bucket_name
}

# Auto-expire temporary Athena query results after 7 days to keep storage near $0
resource "aws_s3_bucket_lifecycle_configuration" "athena_results_cleanup" {
  bucket = data.aws_s3_bucket.athena_results.id

  rule {
    id     = "expire-athena-results-7d"
    status = "Enabled"

    filter {}

    expiration {
      days = 7
    }
  }
}

# ---------------------------------------------------------------------------
# AWS Glue Data Catalog Databases
# ---------------------------------------------------------------------------
locals {
  glue_databases = toset([
    "skyline_raw",
    "skyline_staging",
    "skyline_intermediate",
    "skyline_marts",
    "skyline_seeds",
  ])
}

resource "aws_glue_catalog_database" "skyline" {
  for_each = local.glue_databases
  name     = each.value
}

# ---------------------------------------------------------------------------
# Glue External Tables with Athena Partition Projection ($0 Glue Crawler cost)
# ---------------------------------------------------------------------------
resource "aws_glue_catalog_table" "t100_segment" {
  name          = "t100_segment"
  database_name = aws_glue_catalog_database.skyline["skyline_raw"].name
  table_type    = "EXTERNAL_TABLE"

  parameters = {
    "classification"           = "parquet"
    "parquet.compression"      = "ZSTD"
    "projection.enabled"       = "true"
    "projection.year.type"     = "integer"
    "projection.year.range"    = "2015,2030"
    "projection.month.type"    = "integer"
    "projection.month.range"   = "1,12"
    "storage.location.template" = "s3://${data.aws_s3_bucket.raw.bucket}/t100_segment/year=$${year}/month=$${month}"
  }

  partition_keys {
    name = "year"
    type = "int"
  }

  partition_keys {
    name = "month"
    type = "int"
  }

  storage_descriptor {
    location      = "s3://${data.aws_s3_bucket.raw.bucket}/t100_segment/"
    input_format  = "org.apache.hadoop.hive.ql.io.parquet.MapredParquetInputFormat"
    output_format = "org.apache.hadoop.hive.ql.io.parquet.MapredParquetOutputFormat"

    ser_de_info {
      serialization_library = "org.apache.hadoop.hive.ql.io.parquet.serde.ParquetHiveSerDe"
    }

    columns {
      name = "operating_carrier"
      type = "string"
    }
    columns {
      name = "origin"
      type = "string"
    }
    columns {
      name = "dest"
      type = "string"
    }
    columns {
      name = "distance_miles"
      type = "double"
    }
    columns {
      name = "departures_scheduled"
      type = "bigint"
    }
    columns {
      name = "departures_performed"
      type = "bigint"
    }
    columns {
      name = "seats"
      type = "bigint"
    }
    columns {
      name = "passengers"
      type = "bigint"
    }
    columns {
      name = "aircraft_type"
      type = "string"
    }
    columns {
      name = "service_class"
      type = "string"
    }
  }
}

resource "aws_glue_catalog_table" "db1b_market" {
  name          = "db1b_market"
  database_name = aws_glue_catalog_database.skyline["skyline_raw"].name
  table_type    = "EXTERNAL_TABLE"

  parameters = {
    "classification"            = "parquet"
    "parquet.compression"       = "ZSTD"
    "projection.enabled"        = "true"
    "projection.year.type"      = "integer"
    "projection.year.range"     = "2015,2030"
    "projection.quarter.type"   = "integer"
    "projection.quarter.range"  = "1,4"
    "storage.location.template" = "s3://${data.aws_s3_bucket.raw.bucket}/db1b_market/year=$${year}/quarter=$${quarter}"
  }

  partition_keys {
    name = "year"
    type = "int"
  }

  partition_keys {
    name = "quarter"
    type = "int"
  }

  storage_descriptor {
    location      = "s3://${data.aws_s3_bucket.raw.bucket}/db1b_market/"
    input_format  = "org.apache.hadoop.hive.ql.io.parquet.MapredParquetInputFormat"
    output_format = "org.apache.hadoop.hive.ql.io.parquet.MapredParquetOutputFormat"

    ser_de_info {
      serialization_library = "org.apache.hadoop.hive.ql.io.parquet.serde.ParquetHiveSerDe"
    }

    columns {
      name = "origin"
      type = "string"
    }
    columns {
      name = "dest"
      type = "string"
    }
    columns {
      name = "ticketing_carrier"
      type = "string"
    }
    columns {
      name = "operating_carrier"
      type = "string"
    }
    columns {
      name = "passengers"
      type = "double"
    }
    columns {
      name = "market_fare"
      type = "double"
    }
    columns {
      name = "market_miles_flown"
      type = "double"
    }
    columns {
      name = "nonstop_miles"
      type = "double"
    }
    columns {
      name = "bulk_fare"
      type = "int"
    }
    columns {
      name = "dollar_cred"
      type = "int"
    }
    columns {
      name = "market_coupons"
      type = "int"
    }
  }
}

# ---------------------------------------------------------------------------
# AWS Athena Workgroup (Engine v3 + 5 GB Hard Scan Cap)
# ---------------------------------------------------------------------------
resource "aws_athena_workgroup" "skyline" {
  name        = "skyline_analytics"
  description = "Athena workgroup for The Skies The Limit dbt transformations with 5 GB scan guardrail."
  state       = "ENABLED"

  configuration {
    enforce_workgroup_configuration    = true
    publish_cloudwatch_metrics_enabled = true
    bytes_scanned_cutoff_per_query     = var.athena_scan_limit_bytes

    engine_version {
      selected_engine_version = "Athena engine version 3"
    }

    result_configuration {
      output_location = "s3://${data.aws_s3_bucket.athena_results.bucket}/results/"
    }
  }
}

# ---------------------------------------------------------------------------
# Least-Privilege IAM Policy for Ingestion & dbt-athena
# ---------------------------------------------------------------------------
data "aws_iam_policy_document" "skyline_pipeline" {
  statement {
    sid    = "S3BucketAccess"
    effect = "Allow"
    actions = [
      "s3:ListBucket",
      "s3:GetBucketLocation",
      "s3:GetObject",
      "s3:PutObject",
      "s3:DeleteObject",
    ]
    resources = [
      data.aws_s3_bucket.raw.arn,
      "${data.aws_s3_bucket.raw.arn}/*",
      data.aws_s3_bucket.athena_results.arn,
      "${data.aws_s3_bucket.athena_results.arn}/*",
      data.aws_s3_bucket.iceberg_warehouse.arn,
      "${data.aws_s3_bucket.iceberg_warehouse.arn}/*",
    ]
  }

  statement {
    sid    = "AthenaAccess"
    effect = "Allow"
    actions = [
      "athena:StartQueryExecution",
      "athena:StopQueryExecution",
      "athena:GetQueryExecution",
      "athena:GetQueryResults",
      "athena:GetWorkGroup",
      "athena:ListWorkGroups",
    ]
    resources = ["*"]
  }

  statement {
    sid    = "GlueCatalogAccess"
    effect = "Allow"
    actions = [
      "glue:GetDatabase",
      "glue:GetDatabases",
      "glue:CreateDatabase",
      "glue:GetTable",
      "glue:GetTables",
      "glue:CreateTable",
      "glue:UpdateTable",
      "glue:DeleteTable",
      "glue:GetPartitions",
      "glue:BatchCreatePartition",
      "glue:BatchDeletePartition",
    ]
    resources = ["*"]
  }
}

resource "aws_iam_policy" "skyline_pipeline" {
  name        = "skyline-data-pipeline-policy"
  description = "Least-privilege S3, Glue, and Athena access for The Skies The Limit pipeline."
  policy      = data.aws_iam_policy_document.skyline_pipeline.json
}

# ---------------------------------------------------------------------------
# FinOps Guardrail: AWS Budgets ($10/month alert)
# ---------------------------------------------------------------------------
resource "aws_budgets_budget" "monthly_cost_guardrail" {
  name         = "skyline-monthly-cost-guardrail"
  budget_type  = "COST"
  limit_amount = var.monthly_budget_limit_usd
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 80
    threshold_type             = "PERCENTAGE"
    notification_type          = "ACTUAL"
    subscriber_email_addresses = [var.budget_alert_email]
  }

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 100
    threshold_type             = "PERCENTAGE"
    notification_type          = "FORECASTED"
    subscriber_email_addresses = [var.budget_alert_email]
  }
}
