"""
Authentication Module - Phase 3 & Phase 5
Purpose: JWT token generation, validation, and password hashing.

Features:
- JWT token creation with configurable expiry
- Password hashing using bcrypt
- Token validation and claim extraction
- Refresh token support
"""

import jwt
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any
import bcrypt
import os
import logging

logger = logging.getLogger(__name__)


class AuthConfig:
    """Authentication configuration."""
    
    def __init__(self):
        self.SECRET_KEY = os.getenv('JWT_SECRET_KEY', 'your-secret-key-change-in-production')
        self.ALGORITHM = os.getenv('JWT_ALGORITHM', 'HS256')
        self.ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv('ACCESS_TOKEN_EXPIRE_MINUTES', 30))
        self.REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv('REFRESH_TOKEN_EXPIRE_DAYS', 7))
        
        if self.SECRET_KEY == 'your-secret-key-change-in-production':
            logger.warning("⚠️  Using default JWT secret key! Set JWT_SECRET_KEY environment variable in production!")


class PasswordManager:
    """Handle password hashing and verification."""
    
    @staticmethod
    def hash_password(password: str) -> str:
        """
        Hash password using bcrypt.
        
        Args:
            password: Plain text password
            
        Returns:
            str: Hashed password
        """
        salt = bcrypt.gensalt(rounds=12)
        hashed = bcrypt.hashpw(password.encode('utf-8'), salt)
        return hashed.decode('utf-8')
    
    @staticmethod
    def verify_password(plain_password: str, hashed_password: str) -> bool:
        """
        Verify plain password against hashed password.
        
        Args:
            plain_password: Plain text password to verify
            hashed_password: Stored hashed password
            
        Returns:
            bool: True if password matches, False otherwise
        """
        try:
            return bcrypt.checkpw(
                plain_password.encode('utf-8'),
                hashed_password.encode('utf-8')
            )
        except Exception as e:
            logger.error(f"Error verifying password: {str(e)}")
            return False


class TokenManager:
    """Handle JWT token creation and validation."""
    
    def __init__(self, config: AuthConfig = None):
        self.config = config or AuthConfig()
    
    def create_access_token(self,
                           subject: str,
                           user_id: int,
                           role: str,
                           expires_delta: Optional[timedelta] = None) -> str:
        """
        Create JWT access token.
        
        Args:
            subject: Token subject (usually username)
            user_id: User ID
            role: User role
            expires_delta: Custom expiration time (overrides config)
            
        Returns:
            str: Encoded JWT token
        """
        if expires_delta is None:
            expires_delta = timedelta(minutes=self.config.ACCESS_TOKEN_EXPIRE_MINUTES)
        
        now = datetime.now(timezone.utc)
        expire = now + expires_delta
        
        payload = {
            'sub': subject,
            'user_id': user_id,
            'role': role,
            'iat': now,
            'exp': expire,
            'type': 'access'
        }
        
        try:
            encoded_jwt = jwt.encode(
                payload,
                self.config.SECRET_KEY,
                algorithm=self.config.ALGORITHM
            )
            logger.info(f"Access token created for user {user_id} ({subject})")
            return encoded_jwt
        except Exception as e:
            logger.error(f"Error creating access token: {str(e)}")
            raise
    
    def create_refresh_token(self,
                            subject: str,
                            user_id: int) -> str:
        """
        Create JWT refresh token.
        
        Args:
            subject: Token subject (usually username)
            user_id: User ID
            
        Returns:
            str: Encoded JWT refresh token
        """
        now = datetime.now(timezone.utc)
        expire = now + timedelta(days=self.config.REFRESH_TOKEN_EXPIRE_DAYS)
        
        payload = {
            'sub': subject,
            'user_id': user_id,
            'iat': now,
            'exp': expire,
            'type': 'refresh'
        }
        
        try:
            encoded_jwt = jwt.encode(
                payload,
                self.config.SECRET_KEY,
                algorithm=self.config.ALGORITHM
            )
            logger.info(f"Refresh token created for user {user_id} ({subject})")
            return encoded_jwt
        except Exception as e:
            logger.error(f"Error creating refresh token: {str(e)}")
            raise
    
    def verify_token(self, token: str) -> Dict[str, Any]:
        """
        Verify and decode JWT token.
        
        Args:
            token: JWT token to verify
            
        Returns:
            dict: Decoded token payload
            
        Raises:
            jwt.InvalidTokenError: If token is invalid or expired
        """
        try:
            payload = jwt.decode(
                token,
                self.config.SECRET_KEY,
                algorithms=[self.config.ALGORITHM]
            )
            return payload
        except jwt.ExpiredSignatureError:
            logger.warning(f"Token has expired")
            raise
        except jwt.InvalidTokenError as e:
            logger.warning(f"Invalid token: {str(e)}")
            raise
    
    def extract_user_from_token(self, token: str) -> Optional[Dict[str, Any]]:
        """
        Extract user information from token.
        
        Args:
            token: JWT token
            
        Returns:
            dict or None: User info if valid, None otherwise
        """
        try:
            payload = self.verify_token(token)
            
            if payload.get('type') != 'access':
                logger.warning(f"Invalid token type: {payload.get('type')}")
                return None
            
            return {
                'username': payload.get('sub'),
                'user_id': payload.get('user_id'),
                'role': payload.get('role')
            }
        except Exception as e:
            logger.debug(f"Error extracting user from token: {str(e)}")
            return None
    
    def is_token_expired(self, token: str) -> bool:
        """
        Check if token is expired without raising exception.
        
        Args:
            token: JWT token
            
        Returns:
            bool: True if expired or invalid, False if valid
        """
        try:
            self.verify_token(token)
            return False
        except jwt.ExpiredSignatureError:
            return True
        except jwt.InvalidTokenError:
            return True


# ============================================================================
# AUTHENTICATION HELPER FUNCTIONS
# ============================================================================

def get_password_hash(password: str) -> str:
    """Hash password."""
    return PasswordManager.hash_password(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify password."""
    return PasswordManager.verify_password(plain_password, hashed_password)


def create_token_pair(
    username: str,
    user_id: int,
    role: str,
    token_manager: Optional[TokenManager] = None
) -> Dict[str, str]:
    """
    Create both access and refresh tokens.
    
    Args:
        username: User username
        user_id: User ID
        role: User role
        token_manager: TokenManager instance (creates new if None)
        
    Returns:
        dict: {'access_token': str, 'refresh_token': str}
    """
    if token_manager is None:
        token_manager = TokenManager()
    
    access_token = token_manager.create_access_token(username, user_id, role)
    refresh_token = token_manager.create_refresh_token(username, user_id)
    
    return {
        'access_token': access_token,
        'refresh_token': refresh_token
    }


# ============================================================================
# DECORATORS FOR FASTAPI
# ============================================================================

import inspect
from fastapi import HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthCredentials


def require_auth(required_roles: Optional[list] = None):
    """
    Decorator for FastAPI routes requiring authentication.
    
    Args:
        required_roles: List of required roles (e.g., ['admin'])
    """
    def decorator(func):
        async def wrapper(*args, **kwargs):
            # Extract token from kwargs (injected by FastAPI dependency)
            credentials: HTTPAuthCredentials = kwargs.get('credentials')
            if not credentials:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Missing authentication credentials"
                )
            
            token_manager = TokenManager()
            user = token_manager.extract_user_from_token(credentials.credentials)
            
            if not user:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid or expired token"
                )
            
            # Check role if required
            if required_roles and user['role'] not in required_roles:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Insufficient permissions. Required roles: {required_roles}"
                )
            
            # Add user info to kwargs
            kwargs['current_user'] = user
            
            # Call the actual function
            sig = inspect.signature(func)
            bound_args = sig.bind(*args, **kwargs)
            bound_args.apply_defaults()
            
            return await func(*bound_args.args, **bound_args.kwargs)
        
        return wrapper
    return decorator
