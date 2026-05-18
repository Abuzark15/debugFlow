from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from fastapi import Header, HTTPException, status


@dataclass(frozen=True)
class AuthContext:
    """
    Future-ready auth context (placeholder).

    Intended for:
    - VS Code extension auth (bearer tokens / device flow)
    - GitHub integration (installation tokens)
    """

    subject: str
    token: str


async def optional_bearer_auth(authorization: Optional[str] = Header(default=None)) -> Optional[AuthContext]:
    """
    Placeholder dependency for future authentication.

    For MVP, auth is optional. If you want to enforce auth later:
    - validate bearer token
    - return AuthContext
    - otherwise raise 401
    """
    if not authorization:
        return None

    parts = authorization.split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "INVALID_AUTH", "message": "Invalid Authorization header."},
        )

    token = parts[1].strip()
    # NOTE: Implement token validation here when adding auth.
    return AuthContext(subject="anonymous", token=token)

