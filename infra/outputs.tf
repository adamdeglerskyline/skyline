output "athena_workgroup_name" {
  description = "Name of the Athena workgroup configured for dbt-athena."
  value       = aws_athena_workgroup.skyline.name
}

output "athena_results_s3_uri" {
  description = "S3 staging directory for Athena query results."
  value       = "s3://${data.aws_s3_bucket.athena_results.bucket}/results/"
}

output "iceberg_warehouse_s3_uri" {
  description = "S3 data directory for dbt Iceberg warehouse tables."
  value       = "s3://${data.aws_s3_bucket.iceberg_warehouse.bucket}/warehouse/"
}

output "glue_databases" {
  description = "Glue Data Catalog databases provisioned for Skyline."
  value       = sort([for db in aws_glue_catalog_database.skyline : db.name])
}

output "pipeline_iam_policy_arn" {
  description = "ARN of the least-privilege IAM policy to attach to your pipeline IAM user/role."
  value       = aws_iam_policy.skyline_pipeline.arn
}
