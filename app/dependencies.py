"""
FastAPI dependencies — session store and authentication.

The sessions dict maps bearer tokens to ECampusSession objects.
get_session() is a FastAPI dependency that validates the Authorization header.
"""

import time
import uuid

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import SESSION_EXPIRY, get_logger
from app.models import LoginRequest, LoginResponse
from app.session import ECampusSession

logger = get_logger(__name__)

sessions: dict[str, ECampusSession] = {}


def cleanup_expired() -> None:
    """Remove sessions idle for longer than SESSION_EXPIRY seconds."""
    cutoff = time.time() - SESSION_EXPIRY
    expired = [token for token, session in sessions.items() if session.last_login < cutoff]
    for token in expired:
        sessions[token].close()
        del sessions[token]
    if expired:
        logger.info("Cleaned up %d expired session(s)", len(expired))


def get_session(credentials: HTTPAuthorizationCredentials = Depends(HTTPBearer())) -> ECampusSession:
    """FastAPI dependency — extract and validate session from the Authorization header."""
    if not credentials or not credentials.credentials:
        raise HTTPException(status_code=401, detail="Authorization header must be 'Bearer <token>'")

    token = credentials.credentials.strip()
    session = sessions.get(token)
    if session:
        return session

    raise HTTPException(status_code=401, detail="Invalid or expired token. Please login again.")


def create_session(creds: LoginRequest) -> LoginResponse:
    """Create a new eCampus session, returning a LoginResponse."""
    cleanup_expired()
    session = ECampusSession(creds.rollno, creds.password)
    success = session.login()
    if not success:
        session.close()
        return LoginResponse(success=False, message="Login failed — check credentials", rollno=creds.rollno)

    token = uuid.uuid4().hex
    sessions[token] = session

    logger.info("Session created for %s  token=%s…", creds.rollno, token[:8])
    return LoginResponse(
        success=True,
        message="Login successful",
        rollno=session.student_rollno or creds.rollno,
        token=token,
    )


def destroy_session(authorization: str) -> dict:
    """Destroy the session associated with the given authorization header."""
    token = authorization.removeprefix("Bearer ").strip()
    session = sessions.pop(token, None)
    if session:
        session.close()
        logger.info("Session destroyed  token=%s…", token[:8])
    return {"success": True, "message": "Logged out"}


def close_all_sessions() -> None:
    """Shutdown hook — close every open session."""
    for session in sessions.values():
        session.close()
    sessions.clear()
    logger.info("All sessions closed")