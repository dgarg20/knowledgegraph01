"""MinIO storage client for S3-compatible object storage."""

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError
from pathlib import Path
from src.shared.config import settings
from src.shared.observability import logger


class MinIOClient:
    """S3-compatible storage client for MinIO."""

    def __init__(self):
        self.client = boto3.client(
            's3',
            endpoint_url=f"http{'s' if settings.minio_secure else ''}://{settings.minio_endpoint}",
            aws_access_key_id=settings.minio_access_key,
            aws_secret_access_key=settings.minio_secret_key,
            config=Config(signature_version='s3v4'),
            region_name='us-east-1'
        )
        self._ensure_bucket()

    def _ensure_bucket(self):
        """Create bucket if it doesn't exist."""
        try:
            self.client.head_bucket(Bucket=settings.minio_bucket)
            logger.info("minio_bucket_exists", bucket=settings.minio_bucket)
        except ClientError:
            try:
                self.client.create_bucket(Bucket=settings.minio_bucket)
                logger.info("minio_bucket_created", bucket=settings.minio_bucket)
            except Exception as e:
                logger.error("minio_bucket_creation_failed", bucket=settings.minio_bucket, error=str(e))
                raise

    def upload_file(self, local_path: str, object_key: str) -> bool:
        """
        Upload file to MinIO.

        Args:
            local_path: Local file path
            object_key: Object key in MinIO (e.g., "audio/video123.m4a")

        Returns:
            True if successful
        """
        try:
            self.client.upload_file(local_path, settings.minio_bucket, object_key)
            logger.info(
                "minio_upload_success",
                local_path=local_path,
                object_key=object_key,
                bucket=settings.minio_bucket
            )
            return True
        except Exception as e:
            logger.error(
                "minio_upload_failed",
                local_path=local_path,
                object_key=object_key,
                error=str(e)
            )
            raise

    def download_file(self, object_key: str, local_path: str) -> bool:
        """
        Download file from MinIO.

        Args:
            object_key: Object key in MinIO
            local_path: Local file path to save

        Returns:
            True if successful
        """
        try:
            # Ensure local directory exists
            Path(local_path).parent.mkdir(parents=True, exist_ok=True)

            self.client.download_file(settings.minio_bucket, object_key, local_path)
            logger.info(
                "minio_download_success",
                object_key=object_key,
                local_path=local_path,
                bucket=settings.minio_bucket
            )
            return True
        except Exception as e:
            logger.error(
                "minio_download_failed",
                object_key=object_key,
                local_path=local_path,
                error=str(e)
            )
            raise

    def upload_string(self, content: str, object_key: str) -> bool:
        """
        Upload string content directly to MinIO.

        Args:
            content: String content
            object_key: Object key in MinIO

        Returns:
            True if successful
        """
        try:
            self.client.put_object(
                Bucket=settings.minio_bucket,
                Key=object_key,
                Body=content.encode('utf-8')
            )
            logger.info(
                "minio_upload_string_success",
                object_key=object_key,
                size=len(content)
            )
            return True
        except Exception as e:
            logger.error(
                "minio_upload_string_failed",
                object_key=object_key,
                error=str(e)
            )
            raise

    def download_string(self, object_key: str) -> str:
        """
        Download object as string.

        Args:
            object_key: Object key in MinIO

        Returns:
            Content as string
        """
        try:
            response = self.client.get_object(Bucket=settings.minio_bucket, Key=object_key)
            content = response['Body'].read().decode('utf-8')
            logger.info(
                "minio_download_string_success",
                object_key=object_key,
                size=len(content)
            )
            return content
        except Exception as e:
            logger.error(
                "minio_download_string_failed",
                object_key=object_key,
                error=str(e)
            )
            raise

    def object_exists(self, object_key: str) -> bool:
        """Check if object exists in MinIO."""
        try:
            self.client.head_object(Bucket=settings.minio_bucket, Key=object_key)
            return True
        except ClientError:
            return False

    def delete_object(self, object_key: str) -> bool:
        """Delete object from MinIO."""
        try:
            self.client.delete_object(Bucket=settings.minio_bucket, Key=object_key)
            logger.info("minio_delete_success", object_key=object_key)
            return True
        except Exception as e:
            logger.error("minio_delete_failed", object_key=object_key, error=str(e))
            return False

    def list_objects(self, prefix: str = "") -> list:
        """List objects with given prefix."""
        try:
            response = self.client.list_objects_v2(
                Bucket=settings.minio_bucket,
                Prefix=prefix
            )
            objects = [obj['Key'] for obj in response.get('Contents', [])]
            logger.info("minio_list_success", prefix=prefix, count=len(objects))
            return objects
        except Exception as e:
            logger.error("minio_list_failed", prefix=prefix, error=str(e))
            return []


# Global storage instance
storage = MinIOClient()
