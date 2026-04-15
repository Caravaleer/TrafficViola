"""
Cloud Storage Module - Phase 3
Purpose: Abstract storage layer for evidence videos (S3 or local filesystem).

Features:
- AWS S3 integration with boto3
- Local filesystem fallback
- Signed URL generation for video access
- Automatic bucket creation and configuration
"""

import os
import logging
from typing import Optional, Tuple
from pathlib import Path
import boto3
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)


class StorageConfig:
    """Storage configuration."""
    
    def __init__(self):
        self.STORAGE_TYPE = os.getenv('STORAGE_TYPE', 'local')  # 'local' or 's3'
        self.LOCAL_STORAGE_PATH = os.getenv('LOCAL_STORAGE_PATH', './evidence_videos')
        self.AWS_ACCESS_KEY_ID = os.getenv('AWS_ACCESS_KEY_ID')
        self.AWS_SECRET_ACCESS_KEY = os.getenv('AWS_SECRET_ACCESS_KEY')
        self.AWS_REGION = os.getenv('AWS_REGION', 'us-east-1')
        self.AWS_S3_BUCKET = os.getenv('AWS_S3_BUCKET', 'traffic-violations')
        self.AWS_S3_PREFIX = os.getenv('AWS_S3_PREFIX', 'evidence/')
        self.SIGNED_URL_EXPIRY = int(os.getenv('SIGNED_URL_EXPIRY', 3600))  # 1 hour


class LocalStorageManager:
    """Handle local filesystem storage."""
    
    def __init__(self, base_path: str = None):
        self.base_path = Path(base_path or './evidence_videos')
        self.base_path.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"LocalStorageManager initialized: {self.base_path}")
    
    def upload_file(self, 
                   file_path: str,
                   remote_path: str) -> Tuple[bool, str]:
        """
        Copy file to storage location.
        
        Args:
            file_path: Local file path to upload
            remote_path: Destination path in storage
            
        Returns:
            tuple: (success: bool, url: str)
        """
        try:
            source = Path(file_path)
            if not source.exists():
                logger.error(f"Source file not found: {file_path}")
                return False, ""
            
            dest = self.base_path / remote_path
            dest.parent.mkdir(parents=True, exist_ok=True)
            
            # Copy file
            with open(source, 'rb') as src:
                with open(dest, 'wb') as dst:
                    dst.write(src.read())
            
            file_url = f"file://{dest.absolute()}"
            logger.info(f"File uploaded to local storage: {dest}")
            
            return True, file_url
            
        except Exception as e:
            logger.error(f"Error uploading file to local storage: {str(e)}")
            return False, ""
    
    def delete_file(self, remote_path: str) -> bool:
        """Delete file from storage."""
        try:
            file_path = self.base_path / remote_path
            if file_path.exists():
                file_path.unlink()
                logger.info(f"File deleted from local storage: {file_path}")
                return True
            return False
        except Exception as e:
            logger.error(f"Error deleting file from local storage: {str(e)}")
            return False
    
    def get_file_url(self, remote_path: str) -> str:
        """Get file URL."""
        file_path = self.base_path / remote_path
        return f"file://{file_path.absolute()}"


class S3StorageManager:
    """Handle AWS S3 storage."""
    
    def __init__(self, 
                 bucket_name: str,
                 aws_access_key_id: str = None,
                 aws_secret_access_key: str = None,
                 region_name: str = 'us-east-1',
                 prefix: str = 'evidence/'):
        """
        Initialize S3 storage manager.
        
        Args:
            bucket_name: S3 bucket name
            aws_access_key_id: AWS access key (uses env var if None)
            aws_secret_access_key: AWS secret key (uses env var if None)
            region_name: AWS region
            prefix: Object key prefix
        """
        self.bucket_name = bucket_name
        self.prefix = prefix
        
        try:
            self.s3_client = boto3.client(
                's3',
                aws_access_key_id=aws_access_key_id or os.getenv('AWS_ACCESS_KEY_ID'),
                aws_secret_access_key=aws_secret_access_key or os.getenv('AWS_SECRET_ACCESS_KEY'),
                region_name=region_name
            )
            
            # Create bucket if it doesn't exist
            self._create_bucket_if_not_exists()
            
            logger.info(f"S3StorageManager initialized: bucket={bucket_name}, prefix={prefix}")
            
        except ClientError as e:
            logger.error(f"Error initializing S3 client: {str(e)}")
            raise
    
    def _create_bucket_if_not_exists(self):
        """Create S3 bucket if it doesn't exist."""
        try:
            self.s3_client.head_bucket(Bucket=self.bucket_name)
            logger.info(f"S3 bucket exists: {self.bucket_name}")
        except ClientError as e:
            if e.response['Error']['Code'] == '404':
                # Bucket doesn't exist, create it
                try:
                    self.s3_client.create_bucket(Bucket=self.bucket_name)
                    logger.info(f"S3 bucket created: {self.bucket_name}")
                    self._set_bucket_cors()
                except ClientError as create_error:
                    logger.error(f"Error creating S3 bucket: {str(create_error)}")
            else:
                logger.warning(f"Could not check bucket status: {str(e)}")
    
    def _set_bucket_cors(self):
        """Set CORS policy for bucket."""
        try:
            cors_configuration = {
                'CORSRules': [
                    {
                        'AllowedMethods': ['GET', 'PUT', 'POST'],
                        'AllowedOrigins': ['*'],
                        'AllowedHeaders': ['*'],
                        'ExposeHeaders': ['ETag', 'x-amz-version-id'],
                        'MaxAgeSeconds': 3000
                    }
                ]
            }
            self.s3_client.put_bucket_cors(
                Bucket=self.bucket_name,
                CORSConfiguration=cors_configuration
            )
            logger.info(f"CORS policy set for bucket: {self.bucket_name}")
        except ClientError as e:
            logger.warning(f"Could not set bucket CORS: {str(e)}")
    
    def upload_file(self,
                   file_path: str,
                   remote_path: str) -> Tuple[bool, str]:
        """
        Upload file to S3.
        
        Args:
            file_path: Local file path
            remote_path: S3 object key (relative to prefix)
            
        Returns:
            tuple: (success: bool, url: str)
        """
        try:
            s3_key = f"{self.prefix}{remote_path}"
            
            # Upload file
            self.s3_client.upload_file(
                file_path,
                self.bucket_name,
                s3_key,
                ExtraArgs={'ContentType': 'video/mp4'}
            )
            
            logger.info(f"File uploaded to S3: s3://{self.bucket_name}/{s3_key}")
            
            # Generate public URL (or signed URL if bucket is private)
            url = f"https://{self.bucket_name}.s3.amazonaws.com/{s3_key}"
            
            return True, url
            
        except ClientError as e:
            logger.error(f"Error uploading file to S3: {str(e)}")
            return False, ""
    
    def delete_file(self, remote_path: str) -> bool:
        """Delete file from S3."""
        try:
            s3_key = f"{self.prefix}{remote_path}"
            
            self.s3_client.delete_object(
                Bucket=self.bucket_name,
                Key=s3_key
            )
            
            logger.info(f"File deleted from S3: s3://{self.bucket_name}/{s3_key}")
            return True
            
        except ClientError as e:
            logger.error(f"Error deleting file from S3: {str(e)}")
            return False
    
    def get_signed_url(self, 
                      remote_path: str,
                      expiry_seconds: int = 3600) -> str:
        """
        Get signed URL for file access.
        
        Args:
            remote_path: S3 object key (relative to prefix)
            expiry_seconds: URL expiry time in seconds
            
        Returns:
            str: Signed URL
        """
        try:
            s3_key = f"{self.prefix}{remote_path}"
            
            url = self.s3_client.generate_presigned_url(
                'get_object',
                Params={'Bucket': self.bucket_name, 'Key': s3_key},
                ExpiresIn=expiry_seconds
            )
            
            return url
            
        except ClientError as e:
            logger.error(f"Error generating signed URL: {str(e)}")
            return ""
    
    def get_file_url(self, remote_path: str) -> str:
        """Get public file URL or signed URL."""
        return self.get_signed_url(remote_path)


class StorageFactory:
    """Factory for creating storage managers."""
    
    @staticmethod
    def create_manager(config: StorageConfig = None) -> object:
        """
        Create appropriate storage manager based on configuration.
        
        Args:
            config: StorageConfig instance
            
        Returns:
            LocalStorageManager or S3StorageManager
        """
        if config is None:
            config = StorageConfig()
        
        if config.STORAGE_TYPE == 's3':
            if not config.AWS_ACCESS_KEY_ID or not config.AWS_SECRET_ACCESS_KEY:
                logger.warning("AWS credentials not found, falling back to local storage")
                return LocalStorageManager(config.LOCAL_STORAGE_PATH)
            
            return S3StorageManager(
                bucket_name=config.AWS_S3_BUCKET,
                aws_access_key_id=config.AWS_ACCESS_KEY_ID,
                aws_secret_access_key=config.AWS_SECRET_ACCESS_KEY,
                region_name=config.AWS_REGION,
                prefix=config.AWS_S3_PREFIX
            )
        
        # Default to local storage
        return LocalStorageManager(config.LOCAL_STORAGE_PATH)


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def get_storage_manager(config: StorageConfig = None) -> object:
    """Get storage manager instance."""
    return StorageFactory.create_manager(config)
