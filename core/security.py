import os
import logging
from fastapi import Depends, Request, HTTPException, Response
from fastapi.responses import RedirectResponse
from itsdangerous import URLSafeTimedSerializer, SignatureExpired, BadTimeSignature

logger = logging.getLogger(__name__)

def get_serializer() -> URLSafeTimedSerializer:
    """Dependency to get the URLSafeTimedSerializer instance with the current secret key."""
    secret_key = os.getenv("SESSION_SECRET_KEY", "please_change_this_secret_key")
    return URLSafeTimedSerializer(secret_key)

class AdminLoginRequired(Exception):
    """Custom exception to signal that admin login is required."""
    pass

async def admin_login_required_handler(request: Request, exc: AdminLoginRequired) -> Response:
    """Catches the AdminLoginRequired exception and redirects to the login page."""
    response = RedirectResponse(url="/admin/login", status_code=303)
    # Clear any potentially invalid cookies
    response.delete_cookie("admin_session")
    return response

async def require_admin_login(request: Request, serializer: URLSafeTimedSerializer = Depends(get_serializer)) -> dict:
    """
    FastAPI dependency that verifies the admin session.
    If the session is invalid, it raises an AdminLoginRequired exception,
    which is then caught by the handler to perform a redirect.
    """
    session_cookie = request.cookies.get("admin_session")
    if not session_cookie:
        logger.warning("Admin session cookie not found. Redirecting to login page.")
        raise AdminLoginRequired()
    try:
        # Verify the session, max age 1 hour (3600 seconds)
        data = serializer.loads(session_cookie, max_age=3600)
        logger.info(f"Admin session is valid for user: {data.get('username')}")
        return data
    except (SignatureExpired, BadTimeSignature) as e:
        logger.warning(f"Admin session cookie is invalid or expired: {e}. Redirecting to login page.")
        raise AdminLoginRequired()