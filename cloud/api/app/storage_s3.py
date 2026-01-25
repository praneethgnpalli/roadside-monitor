import boto3
from botocore.config import Config
from app.settings import settings


import boto3
from botocore.config import Config
from app.settings import settings

def _client():
    cfg = Config(retries={"max_attempts": 5, "mode": "standard"}, s3={"addressing_style": "path"})
    kwargs = dict(
        region_name=settings.s3_region,
        endpoint_url=settings.s3_endpoint or None,
        config=cfg,
    )
    # Only pass explicit keys if provided; otherwise boto3 reads /run/aws/credentials via AWS_PROFILE
    if settings.s3_access_key_id and settings.s3_secret_access_key:
        kwargs["aws_access_key_id"] = settings.s3_access_key_id
        kwargs["aws_secret_access_key"] = settings.s3_secret_access_key
    return boto3.client("s3", **kwargs)



def presign_put(key: str, content_type: str) -> str:
    return _client().generate_presigned_url(
        "put_object",
        Params={"Bucket": settings.s3_bucket, "Key": key, "ContentType": content_type},
        ExpiresIn=settings.presigned_put_ttl_seconds,
    )


def presign_get(key: str) -> str:
    return _client().generate_presigned_url(
        "get_object",
        Params={"Bucket": settings.s3_bucket, "Key": key},
        ExpiresIn=settings.signed_url_ttl_seconds,
    )
