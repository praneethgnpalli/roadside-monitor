from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str
    base_url: str = "http://localhost:8000"

    jwt_secret: str
    jwt_issuer: str = "roadmon"
    jwt_ttl_minutes: int = 60 * 24

    device_api_key: str = "change_me"

    s3_bucket: str
    s3_region: str = "us-east-1"
    s3_endpoint: str | None = None
    s3_access_key_id: str | None = None
    s3_secret_access_key: str | None = None

    presigned_put_ttl_seconds: int = 900
    signed_url_ttl_seconds: int = 600
    max_upload_mb: int = 50


settings = Settings()
