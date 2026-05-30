"""
TechCart — Auth Middleware
---------------------------
Flask middleware that:
  1. Verifies the caller presents a valid Bearer token (Azure AD JWT).
  2. Extracts the principal's role from the token claims.
  3. Rejects requests that lack the minimum required role for blob access.

Why this layer matters
-----------------------
Even with private containers and scoped SAS tokens, the /assets endpoint
must not hand out download URLs to unauthenticated callers — otherwise an
attacker could enumerate blob names and obtain fresh SAS URLs on demand.

This middleware closes that loop: no JWT → no SAS URL.
"""

import logging
from collections.abc import Callable
from functools import wraps

import jwt  # PyJWT
from flask import Request, abort, g, request

logger = logging.getLogger(__name__)

# ── Azure AD JWT validation settings ─────────────────────────────────────────
# In production load these from environment / Key Vault.
_AAD_TENANT_ID: str = ""  # set via AZURE_TENANT_ID env var
_AAD_CLIENT_ID: str = ""  # set via AZURE_CLIENT_ID env var
_AAD_JWKS_URL_TEMPLATE: str = "https://login.microsoftonline.com/{tenant}/discovery/v2.0/keys"

# Map app roles (defined in AAD app manifest) → numeric privilege level.
_ROLE_LEVELS: dict[str, int] = {
    "asset_reader": 10,
    "asset_uploader": 20,
    "asset_manager": 30,
}
_MINIMUM_ROLE_LEVEL: int = 10  # any authenticated user must have at least reader


class AuthMiddleware:
    """WSGI-compatible middleware; also exposes Flask decorators."""

    def __init__(self, app, tenant_id: str, client_id: str) -> None:
        self._app = app
        self._tenant_id = tenant_id
        self._client_id = client_id
        self._jwks_client = jwt.PyJWKClient(_AAD_JWKS_URL_TEMPLATE.format(tenant=tenant_id))

    # ── Flask decorator ───────────────────────────────────────────────────

    def require_role(self, minimum_role: str) -> Callable:
        """Decorator: abort(403) if caller's role is below `minimum_role`."""
        required_level = _ROLE_LEVELS.get(minimum_role)
        if required_level is None:
            raise ValueError(f"Unknown role: {minimum_role}")

        def decorator(fn: Callable) -> Callable:
            @wraps(fn)
            def wrapper(*args, **kwargs):
                claims = self._authenticate(request)
                caller_level = self._extract_role_level(claims)
                if caller_level < required_level:
                    logger.warning(
                        "Access denied: principal=%s role_level=%d required=%d path=%s",
                        claims.get("sub", "unknown"),
                        caller_level,
                        required_level,
                        request.path,
                    )
                    abort(403, description="Insufficient role for this operation.")
                g.principal_id = claims.get("sub")
                g.principal_roles = claims.get("roles", [])
                return fn(*args, **kwargs)

            return wrapper

        return decorator

    # ── Internals ─────────────────────────────────────────────────────────

    def _authenticate(self, req: Request) -> dict:
        """Validate the Bearer JWT and return its claims."""
        auth_header = req.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            abort(401, description="Missing or malformed Authorization header.")

        token = auth_header[len("Bearer ") :]
        try:
            signing_key = self._jwks_client.get_signing_key_from_jwt(token)
            claims = jwt.decode(
                token,
                signing_key.key,
                algorithms=["RS256"],
                audience=self._client_id,
                options={"require": ["exp", "iat", "sub", "aud"]},
            )
        except jwt.ExpiredSignatureError:
            abort(401, description="Token has expired.")
        except jwt.InvalidTokenError as exc:
            logger.warning("JWT validation failed: %s", exc)
            abort(401, description="Invalid token.")

        return claims

    @staticmethod
    def _extract_role_level(claims: dict) -> int:
        roles: list[str] = claims.get("roles", [])
        return max((_ROLE_LEVELS.get(r, 0) for r in roles), default=0)


def build_auth_middleware(app, tenant_id: str, client_id: str) -> AuthMiddleware:
    return AuthMiddleware(app, tenant_id=tenant_id, client_id=client_id)
