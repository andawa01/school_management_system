"""Private object storage.

Production uses an S3-compatible bucket (AWS S3, Cloudflare R2,
Backblaze B2 or Wasabi). Development and tests use an in-memory store
when no S3 settings are present. Files never go in the database.
"""

import asyncio
from typing import Protocol

from app.core.config import settings


class Storage(Protocol):
    async def put(self, key: str, data: bytes, content_type: str) -> None: ...

    async def get(self, key: str) -> bytes: ...

    async def delete(self, key: str) -> None: ...


class InMemoryStorage:
    """A simple store for development and tests. Not for production."""

    def __init__(self) -> None:
        self._data: dict[str, bytes] = {}

    async def put(self, key: str, data: bytes, content_type: str) -> None:
        self._data[key] = data

    async def get(self, key: str) -> bytes:
        return self._data[key]

    async def delete(self, key: str) -> None:
        self._data.pop(key, None)


class S3Storage:
    """Store objects in a private S3-compatible bucket."""

    def __init__(self) -> None:
        self._client = None

    def _client_or_build(self):  # noqa: ANN202
        if self._client is None:
            import boto3

            self._client = boto3.client(
                "s3",
                region_name=settings.S3_REGION,
                endpoint_url=settings.S3_ENDPOINT_URL or None,
                aws_access_key_id=settings.S3_ACCESS_KEY_ID,
                aws_secret_access_key=settings.S3_SECRET_ACCESS_KEY,
            )
        return self._client

    def _bucket(self) -> str:
        if not settings.S3_BUCKET:
            raise RuntimeError("S3_BUCKET is not configured.")
        return settings.S3_BUCKET

    async def put(self, key: str, data: bytes, content_type: str) -> None:
        client = self._client_or_build()
        await asyncio.to_thread(
            client.put_object,
            Bucket=self._bucket(),
            Key=key,
            Body=data,
            ContentType=content_type,
        )

    async def get(self, key: str) -> bytes:
        client = self._client_or_build()
        response = await asyncio.to_thread(
            client.get_object,
            Bucket=self._bucket(),
            Key=key,
        )
        body = response["Body"]
        return await asyncio.to_thread(body.read)

    async def delete(self, key: str) -> None:
        client = self._client_or_build()
        await asyncio.to_thread(
            client.delete_object,
            Bucket=self._bucket(),
            Key=key,
        )


_storage: Storage | None = None


def get_storage() -> Storage:
    """Return the configured storage backend, built once."""

    global _storage

    if _storage is None:
        _storage = S3Storage() if settings.storage_uses_s3 else InMemoryStorage()

    return _storage
