variable "aws_region" {
  description = "AWS region where the S3 buckets, Glue catalog, and Athena workgroup live."
  type        = string
  default     = "us-east-1"
}

variable "raw_bucket_name" {
  description = "Name of the existing S3 bucket storing raw partitioned BTS Parquet files."
  type        = string
}

variable "athena_results_bucket_name" {
  description = "Name of the existing S3 bucket storing Athena query results."
  type        = string
}

variable "iceberg_warehouse_bucket_name" {
  description = "Name of the existing S3 bucket storing dbt Athena/Iceberg warehouse tables."
  type        = string
}

variable "budget_alert_email" {
  description = "Email address to receive AWS Budgets cost alerts."
  type        = string
}

variable "monthly_budget_limit_usd" {
  description = "Monthly AWS spend threshold in USD for budget alerts."
  type        = string
  default     = "10"
}

variable "athena_scan_limit_bytes" {
  description = "Hard per-query data scan cap in bytes for the Athena workgroup (default: 5 GB)."
  type        = number
  default     = 5368709120
}
