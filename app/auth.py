"""Entra ID (Azure AD) authentication middleware."""

import logging
from typing import Optional

import jwt
import requests
from fastapi import HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import settings

logger = logging.getLogger(__name__)

security = HTTPBearer(auto_error=False)

# Cache for JWKS keys
_jwks_cache: dict = {}


def _get_jwks() -> dict:
    """Fetch and cache the Entra ID JSON Web Key Set."""
    global _jwks_cache
    if _jwks_cache:
        return _jwks_cache

    openid_config_url = f"{settings.authority}/v2.0/.well-known/openid-configuration"
    config = requests.get(openid_config_url, timeout=10).json()
    jwks_url = config["jwks_uri"]
    _jwks_cache = requests.get(jwks_url, timeout=10).json()
    return _jwks_cache


def _get_signing_key(token: str) -> jwt.algorithms.RSAAlgorithm:
    """Get the signing key for the given token."""
    jwks = _get_jwks()
    unverified_header = jwt.get_unverified_header(token)
    kid = unverified_header.get("kid")

    for key in jwks.get("keys", []):
        if key["kid"] == kid:
            return jwt.algorithms.RSAAlgorithm.from_jwk(key)

    raise HTTPException(status_code=401, detail="Unable to find signing key")


def validate_token(token: str) -> dict:
    """Validate an Entra ID access token and return the claims."""
    try:
        signing_key = _get_signing_key(token)

        # Log token claims for debugging (without signature verification first)
        try:
            unverified = jwt.decode(token, options={"verify_signature": False})
            logger.info(f"Token claims - aud: {unverified.get('aud')}, iss: {unverified.get('iss')}, ver: {unverified.get('ver')}")
        except Exception as e:
            logger.warning(f"Could not decode unverified token: {e}")

        # Accept both api://{clientId} and {clientId} as valid audiences
        valid_audiences = [
            settings.client_id,
            f"api://{settings.client_id}",
        ]

        # v1 and v2 issuers
        valid_issuers = [
            f"https://login.microsoftonline.com/{settings.tenant_id}/v2.0",
            f"https://sts.windows.net/{settings.tenant_id}/",
        ]

        claims = jwt.decode(
            token,
            signing_key,
            algorithms=["RS256"],
            audience=valid_audiences,
            issuer=valid_issuers,
            options={"verify_exp": True},
        )

        return claims
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token has expired")
    except jwt.InvalidTokenError as e:
        logger.warning(f"Invalid token: {e}")
        raise HTTPException(status_code=401, detail="Invalid token")


async def get_current_user(request: Request) -> Optional[dict]:
    """Extract and validate the bearer token from the request.

    In development mode, authentication is skipped.
    """
    if settings.is_dev:
        return {"name": "Developer", "preferred_username": "dev@localhost"}

    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="Missing or invalid Authorization header",
        )

    token = auth_header.split(" ", 1)[1]
    return validate_token(token)
