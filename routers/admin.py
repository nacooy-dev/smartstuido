import os
import shutil
import traceback
import logging
from typing import Optional

from fastapi import APIRouter, Depends, Request, Form, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from itsdangerous import URLSafeTimedSerializer
from dotenv import set_key, load_dotenv
import mysql.connector

from core.database import get_db_connection, db_manager
from core.security import require_admin_login, get_serializer
from services.dify_client import call_dify_stream

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/admin",
    tags=["Admin"],
    dependencies=[Depends(require_admin_login)],
    responses={404: {"description": "Not found"}},
)

public_router = APIRouter(
    tags=["Admin"],
)

# Note: We are using the main app's `templates` instance.
# This is fine for this project size, but in very large projects,
# you might pass `templates` as a dependency.
from core.templating import templates

@router.get("/", response_class=HTMLResponse)
async def admin_dashboard(request: Request):
    """Admin dashboard."""
    return templates.TemplateResponse("admin_dashboard.html", {"request": request, "version": "1.3.8"})

@router.get("/config", response_class=HTMLResponse)
async def config_interface():
    """Configuration interface page."""
    try:
        with open("config.html", "r", encoding="utf-8") as f:
            html_content = f.read()
        return HTMLResponse(content=html_content)
    except FileNotFoundError:
        return HTMLResponse(content="<h1>Error: config.html not found</h1>", status_code=404)

@router.get("/api/config")
async def get_config_values():
    """Get current configuration values to populate the form."""
    return {
        "db_host": os.getenv("DB_HOST", ""),
        "db_port": os.getenv("DB_PORT", ""),
        "db_name": os.getenv("DB_NAME", ""),
        "db_user": os.getenv("DB_USER", ""),
        "db_password": os.getenv("DB_PASSWORD", ""),
        "api_key": os.getenv("API_KEY", ""),
        "dify_api_url": os.getenv("DIFY_API_URL", ""),
        "dify_api_key": os.getenv("DIFY_API_KEY", ""),
        "dify_app_id": os.getenv("DIFY_APP_ID", ""),
        "dify_app_type": os.getenv("DIFY_APP_TYPE", "chat"),
        "sso_endpoint": os.getenv("SSO_ENDPOINT", ""),
        "sso_client_id": os.getenv("SSO_CLIENT_ID", ""),
        "sso_client_secret": os.getenv("SSO_CLIENT_SECRET", ""),
        "admin_username": os.getenv("ADMIN_USERNAME", ""),
    }

@router.post("/api/config")
async def save_config(request: Request):
    """Save configuration to the .env file."""
    try:
        form_data = await request.form()
        env_file_path = ".env"

        if not os.path.exists(env_file_path):
            shutil.copy(".env.example", env_file_path)

        for key, value in form_data.items():
            if key.upper() == "ADMIN_PASSWORD" and not value:
                continue
            set_key(env_file_path, key.upper(), value)
        
        load_dotenv(override=True)
        db_manager._pool = None
        logger.info("Database connection pool has been reset and will use new config on next request.")

        logger.info("Configuration successfully saved to .env file.")
        return JSONResponse(
            status_code=200,
            content={"status": "success", "message": "Configuration saved and reloaded."}
        )
    except Exception as e:
        logger.error(f"Failed to save config: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to save config: {str(e)}")

@router.get("/logout")
async def admin_logout():
    """Handle admin logout."""
    response = RedirectResponse(url="/admin/login", status_code=303)
    response.delete_cookie("admin_session")
    return response

@router.get("/dify-test", response_class=HTMLResponse)
async def dify_test_page():
    """Provide a page for testing Dify integration."""
    try:
        with open("dify_test.html", "r", encoding="utf-8") as f:
            html_content = f.read()
        return HTMLResponse(content=html_content)
    except FileNotFoundError:
        return HTMLResponse(content="<h1>Error: dify_test.html not found</h1>", status_code=404)

@router.post("/test-dify")
async def handle_dify_test(
    request: Request,
    db_conn: mysql.connector.connection.MySQLConnection = Depends(get_db_connection),
):
    """Handle Dify integration test requests and stream the response."""
    try:
        data = await request.json()
        user_id = data.get("user_id")
        query = data.get("query")
        logger.info(f"[Dify Test] Received test request, user_id: '{user_id}', query: '{query}'")

        if not user_id or not query:
            raise HTTPException(status_code=400, detail="user_id and query cannot be empty")

        # This needs the profile_generator instance from main.py
        from main import profile_generator
        profile_data = profile_generator.get_user_profile(db_conn, user_id)
        if "error" in profile_data:
            raise HTTPException(status_code=404, detail=f"Failed to get user profile: {profile_data['error']}")
        
        user_profile_description = profile_data.get("user_profile_description", "")
        logger.info(f"[Dify Test] User profile obtained, length: {len(user_profile_description)} chars")

        return await call_dify_stream(user_id, query, user_profile_description)

    except Exception as e:
        tb_str = traceback.format_exc()
        logger.error(f"[Dify Test] An unexpected error occurred during testing: {e}\n{tb_str}")
        return JSONResponse(status_code=500, content={"detail": "Test failed: Internal server error, please check logs."})


# These routes do not require authentication
@public_router.get("/admin/login", response_class=HTMLResponse)
async def admin_login_page(request: Request, error: Optional[str] = None):
    """Display the admin login page."""
    return templates.TemplateResponse("admin_login.html", {"request": request, "error": error})

@public_router.post("/admin/login")
async def handle_admin_login(username: str = Form(...), password: str = Form(...), serializer: URLSafeTimedSerializer = Depends(get_serializer)):
    """Handle admin login requests."""
    admin_user = os.getenv("ADMIN_USERNAME", "admin")
    admin_pass = os.getenv("ADMIN_PASSWORD", "admin")

    if username == admin_user and password == admin_pass:
        response = RedirectResponse(url="/admin", status_code=303)
        session_data = {"username": username}
        session_cookie = serializer.dumps(session_data)
        response.set_cookie(key="admin_session", value=session_cookie, httponly=True, max_age=3600, samesite="lax")
        return response
    else:
        return RedirectResponse(url="/admin/login?error=1", status_code=303)


# A simple health check for the admin router itself, useful for debugging
@router.get("/health")
async def admin_health_check():
    return {"status": "ok", "message": "Admin router is healthy"}


# The main app will need to import `router` and `public_router`