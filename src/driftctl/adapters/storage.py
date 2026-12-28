"""Normalize S3 configuration from Terraform and the S3 API."""


def encryption_settings(settings: dict) -> dict:
    algorithm = settings.get("sse_algorithm") or settings.get("SSEAlgorithm")
    key = settings.get("kms_master_key_id") or settings.get("KMSMasterKeyID")
    return {"sse_algorithm": algorithm, "kms_master_key_id": key} if algorithm or key else {}


def public_access_block(settings: dict) -> dict[str, bool]:
    return {
        "block_public_acls": bool(settings.get("block_public_acls", settings.get("BlockPublicAcls"))),
        "ignore_public_acls": bool(settings.get("ignore_public_acls", settings.get("IgnorePublicAcls"))),
        "block_public_policy": bool(settings.get("block_public_policy", settings.get("BlockPublicPolicy"))),
        "restrict_public_buckets": bool(settings.get("restrict_public_buckets", settings.get("RestrictPublicBuckets"))),
    }
