"""Upload local Hive-partitioned Parquet datasets to the AWS S3 raw zone."""

from __future__ import annotations

import argparse
from pathlib import Path


def collect_parquet_uploads(local_dir: Path, s3_prefix: str) -> list[tuple[Path, str]]:
    """Return (local_file, s3_key) pairs preserving Hive partition directory layout."""
    if not local_dir.exists():
        raise FileNotFoundError(f"Local directory does not exist: {local_dir}")

    prefix = s3_prefix.strip("/")
    uploads: list[tuple[Path, str]] = []
    for file_path in sorted(local_dir.rglob("*.parquet")):
        rel_posix = file_path.relative_to(local_dir).as_posix()
        s3_key = f"{prefix}/{rel_posix}" if prefix else rel_posix
        uploads.append((file_path, s3_key))
    return uploads


def sync_parquet_to_s3(
    local_dir: Path,
    bucket: str,
    prefix: str,
    dry_run: bool = False,
) -> list[str]:
    """Upload all Parquet files under local_dir to s3://{bucket}/{prefix}/..."""
    uploads = collect_parquet_uploads(local_dir, prefix)
    if dry_run:
        return [f"s3://{bucket}/{key}" for _, key in uploads]

    import boto3

    s3 = boto3.client("s3")
    uploaded_uris: list[str] = []
    for local_file, s3_key in uploads:
        s3.upload_file(str(local_file), bucket, s3_key)
        uploaded_uris.append(f"s3://{bucket}/{s3_key}")
    return uploaded_uris


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync local Hive-partitioned Parquet to AWS S3.")
    parser.add_argument("--local-dir", type=Path, required=True, help="Local dataset directory")
    parser.add_argument("--bucket", type=str, required=True, help="Target S3 raw bucket name")
    parser.add_argument(
        "--prefix",
        type=str,
        required=True,
        help="S3 key prefix (e.g. t100_segment or db1b_market)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="List S3 URIs that would be uploaded without calling AWS",
    )
    args = parser.parse_args()

    uris = sync_parquet_to_s3(args.local_dir, args.bucket, args.prefix, dry_run=args.dry_run)
    action = "Would upload" if args.dry_run else "Uploaded"
    print(f"{action} {len(uris)} Parquet files to s3://{args.bucket}/{args.prefix.strip('/')}/")
    for uri in uris[:10]:
        print(f"  - {uri}")
    if len(uris) > 10:
        print(f"  ... and {len(uris) - 10} more")


if __name__ == "__main__":
    main()
