# AWS Infrastructure (Terraform)

This directory provisions the serverless AWS Lakehouse for **The Skies The Limit** on top of your three existing S3 buckets (`raw`, `athena-results`, and `iceberg-warehouse`):

- **AWS Glue Data Catalog**: `skyline_raw`, `skyline_staging`, `skyline_intermediate`, `skyline_marts`, `skyline_seeds`
- **Glue External Tables (`t100_segment`, `db1b_market`)**: Configured with **Athena Partition Projection** (instant partition discovery, \$0 Glue Crawler cost)
- **AWS Athena Workgroup (`skyline_analytics`)**: Engine v3 (Apache Iceberg support) + **5 GB per-query scan limit**
- **S3 Lifecycle Rule**: Auto-expires temporary Athena query outputs after 7 days
- **IAM Policy (`skyline-data-pipeline-policy`)**: Least-privilege S3 + Glue + Athena permissions
- **AWS Budgets Alert**: Emails you at 80% actual and 100% forecasted of your **\$10/month** guardrail

## Prerequisites (Windows PowerShell)

Install AWS CLI and Terraform via `winget`:
```powershell
winget install Amazon.AWSCLI
winget install Hashicorp.Terraform
```

Configure AWS credentials (use an IAM user with admin/setup permissions, not root):
```powershell
aws configure
```

## Deploy

```powershell
cd infra
Copy-Item terraform.tfvars.example terraform.tfvars
# Edit terraform.tfvars with your exact 3 bucket names, region, and email

terraform init
terraform plan
terraform apply
```
