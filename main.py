"""
智能体个性化学习系统 - FastAPI服务
支持统一身份认证和多维度用户画像查询
"""

import os
import logging
import re
from typing import Optional, Dict, Any
from datetime import datetime

from fastapi import FastAPI, HTTPException, Security, Depends, Request, Form, UploadFile, File
from fastapi.security import APIKeyHeader
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
import mysql.connector
from mysql.connector import pooling, Error
import json
import shutil
from dotenv import load_dotenv, set_key, dotenv_values
import traceback
import requests
from starlette.exceptions import HTTPException as StarletteHTTPException
from itsdangerous import URLSafeTimedSerializer, SignatureExpired, BadTimeSignature

# Import authentication and routing modules
from auth_integration import get_current_user, get_optional_user, require_roles, create_access_token
from core.database import get_db_connection, db_manager
from core.security import AdminLoginRequired, admin_login_required_handler, get_serializer
from core.templating import templates
from services import local_auth_service
from services.dify_client import call_dify_stream
from services.profile_generator import profile_generator
from routers import admin

# 在所有代码之前加载.env文件
# --- Robust Configuration Loading ---
# 手动加载.env文件并强制覆盖os.environ，以解决系统环境变量冲突问题。
env_vars = dotenv_values(".env")
if env_vars:
    os.environ.update(env_vars)
    print("✅ .env file loaded and environment variables have been updated.")
else:
    print("⚠️ .env file not found or is empty. Using system environment variables only.")

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# FastAPI应用实例
app = FastAPI(
    title="智能体个性化学习系统API",
    description="为Dify智能体提供用户画像查询服务，支持统一身份认证和多维度用户信息整合",
    version="3.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS中间件配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产环境中应该限制具体域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register custom exception handler
app.add_exception_handler(AdminLoginRequired, admin_login_required_handler)

# 创建必要的目录
os.makedirs("static", exist_ok=True)
os.makedirs("templates", exist_ok=True)

# 静态文件和模板配置
app.mount("/static", StaticFiles(directory="static"), name="static")
app.mount("/public", StaticFiles(directory="public"), name="public")

# API密钥验证
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=True)

def verify_api_key(api_key: str = Security(api_key_header)):
    """验证API密钥"""
    expected_api_key = os.getenv("API_KEY") or "dify-agent-secret-key-2024"
    if api_key != expected_api_key:
        raise HTTPException(
            status_code=403,
            detail="Invalid API key"
        )
    return api_key

# Include the admin router
app.include_router(admin.router)
app.include_router(admin.public_router)

# API端点定义

@app.get("/", response_class=HTMLResponse)
async def root():
    """生产环境根路径。未来将重定向到SSO，当前重定向到本地登录页面。"""
    return RedirectResponse(url="/login")

@app.get("/demo", response_class=HTMLResponse)
async def demo_root(request: Request):
    """演示环境欢迎页面，提供所有演示功能的入口。"""
    return templates.TemplateResponse("welcome_demo.html", {"request": request, "version": "3.0.0"})

@app.get('/favicon.ico', include_in_schema=False)
async def favicon():
    """Provide a favicon to prevent 404 errors in logs."""
    return Response(status_code=204)

@app.get("/health")
async def health_check(db_conn: mysql.connector.connection.MySQLConnection = Depends(get_db_connection)):
    """健康检查端点"""
    db_status = "healthy" if db_conn and db_conn.is_connected() else "unhealthy"
    db_output = "Database connection is healthy." if db_status == "healthy" else "Database connection failed."

    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "database": db_status,
        "version": "3.0.0",
        # 关键修复：添加Log字段以匹配前端期望的数据结构，防止UI崩溃。
        # The frontend seems to expect a health log similar to Docker's health check status.
        "Log": [
            {
                "Output": db_output
            }
        ]
    }

@app.get("/get_user_profile")
async def get_user_profile(
    user_id: str,
    db_conn: mysql.connector.connection.MySQLConnection = Depends(get_db_connection),
    api_key: str = Depends(verify_api_key),
    include_raw_data: bool = False
):
    """
    获取用户画像信息（API Key认证方式，用于Dify调用）
    """
    try:
        logger.info(f"正在查询用户画像: {user_id}")

        # 获取用户画像
        profile_data = profile_generator.get_user_profile(db_conn, user_id)

        if "error" in profile_data:
            raise HTTPException(status_code=404, detail=profile_data["error"])

        # 构建响应数据
        response_data = {
            "user_id": user_id,
            "user_profile_description": profile_data["user_profile_description"],
            "timestamp": datetime.now().isoformat(),
            "status": "success"
        }

        # 如果需要包含原始数据
        if include_raw_data:
            response_data["raw_data"] = profile_data["raw_data"]

        logger.info(f"用户画像查询成功: {user_id}")
        return response_data

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"查询用户画像时发生错误: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"查询用户画像失败: {str(e)}"
        )

@app.post("/batch_user_profiles")
async def batch_get_user_profiles(
    user_ids: list[str],
    db_conn: mysql.connector.connection.MySQLConnection = Depends(get_db_connection),
    api_key: str = Depends(verify_api_key),
    include_raw_data: bool = False
):
    """
    批量获取用户画像信息

    Args:
        user_ids: 用户ID列表
        include_raw_data: 是否包含原始数据

    Returns:
        批量用户画像信息
    """
    try:
        if len(user_ids) > 50:  # 限制批量查询数量
            raise HTTPException(status_code=400, detail="批量查询用户数量不能超过50个")

        results = []
        for user_id in user_ids:
            try:
                profile_data = profile_generator.get_user_profile(db_conn, user_id)
                if "error" not in profile_data:
                    result = {
                        "user_id": user_id,
                        "user_profile_description": profile_data["user_profile_description"],
                        "status": "success"
                    }
                    if include_raw_data:
                        result["raw_data"] = profile_data["raw_data"]
                else:
                    result = {
                        "user_id": user_id,
                        "error": profile_data["error"],
                        "status": "error"
                    }
                results.append(result)
            except Exception as e:
                results.append({
                    "user_id": user_id,
                    "error": str(e),
                    "status": "error"
                })

        return {
            "results": results,
            "total_count": len(user_ids),
            "success_count": len([r for r in results if r["status"] == "success"]),
            "timestamp": datetime.now().isoformat()
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"批量查询用户画像时发生错误: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"批量查询失败: {str(e)}"
        )

@app.get("/profile/me")
async def get_my_profile(
    current_user: dict = Depends(get_current_user),
    db_conn: mysql.connector.connection.MySQLConnection = Depends(get_db_connection),
    include_raw_data: bool = False
):
    """
    获取当前认证用户的画像信息（SSO认证方式）
    """
    try:
        user_id = current_user.get('user_id')
        if not user_id:
            raise HTTPException(status_code=400, detail="无法获取用户ID")

        logger.info(f"正在查询当前用户画像: {user_id}")

        # 获取用户画像
        profile_data = profile_generator.get_user_profile(db_conn, user_id)

        if "error" in profile_data:
            raise HTTPException(status_code=404, detail=profile_data["error"])

        # 构建响应数据
        response_data = {
            "user_id": user_id,
            "user_profile_description": profile_data["user_profile_description"],
            "auth_info": {
                "username": current_user.get('username'),
                "real_name": current_user.get('real_name'),
                "email": current_user.get('email')
            },
            "timestamp": datetime.now().isoformat(),
            "status": "success"
        }

        # 如果需要包含原始数据
        if include_raw_data:
            response_data["raw_data"] = profile_data["raw_data"]

        logger.info(f"当前用户画像查询成功: {user_id}")
        return response_data

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"查询当前用户画像时发生错误: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"查询用户画像失败: {str(e)}"
        )

@app.get("/profile/{target_user_id}")
async def get_user_profile_by_id(
    target_user_id: str,
    db_conn: mysql.connector.connection.MySQLConnection = Depends(get_db_connection),
    current_user: dict = Depends(require_roles(["admin", "teacher"])),
    include_raw_data: bool = False
):
    """
    根据用户ID获取指定用户的画像信息（需要管理员或教师权限）
    """
    try:
        logger.info(f"管理员 {current_user.get('user_id')} 正在查询用户画像: {target_user_id}")

        # 获取用户画像
        profile_data = profile_generator.get_user_profile(db_conn, target_user_id)

        if "error" in profile_data:
            raise HTTPException(status_code=404, detail=profile_data["error"])

        # 构建响应数据
        response_data = {
            "user_id": target_user_id,
            "user_profile_description": profile_data["user_profile_description"],
            "queried_by": {
                "user_id": current_user.get('user_id'),
                "username": current_user.get('username')
            },
            "timestamp": datetime.now().isoformat(),
            "status": "success"
        }

        # 如果需要包含原始数据
        if include_raw_data:
            response_data["raw_data"] = profile_data["raw_data"]

        logger.info(f"用户画像查询成功: {target_user_id}")
        return response_data

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"查询指定用户画像时发生错误: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"查询用户画像失败: {str(e)}"
        )

@app.get("/auth/userinfo")
async def get_user_info(current_user: dict = Depends(get_current_user)):
    """
    获取当前认证用户的基本信息
    """
    return {
        "user_id": current_user.get('user_id'),
        "username": current_user.get('username'),
        "real_name": current_user.get('real_name'),
        "email": current_user.get('email'),
        "roles": current_user.get('roles', []),
        "departments": current_user.get('departments', []),
        "token_type": current_user.get('token_type'),
        "timestamp": datetime.now().isoformat()
    }

# ==================== 身份认证相关路由 ====================

# ==================== Demo Routes (Special Version) ====================

async def require_demo_login(request: Request, serializer: URLSafeTimedSerializer = Depends(get_serializer)):
    """FastAPI依赖项，验证演示用户的会话。如果无效，则重定向到登录页面。"""
    session_cookie = request.cookies.get("demo_user_session")
    if not session_cookie:
        return RedirectResponse(url="/demo/login", status_code=303)
    try:
        # 为了方便演示，会话有效期设置为8小时
        data = serializer.loads(session_cookie, max_age=8 * 3600)
        return data
    except (SignatureExpired, BadTimeSignature):
        response = RedirectResponse(url="/demo/login", status_code=303)
        response.delete_cookie("demo_user_session")
        return response

@app.get("/demo/login", response_class=HTMLResponse)
async def demo_login_page(request: Request, error: Optional[str] = None):
    """显示演示版本的登录页面。"""
    return templates.TemplateResponse("login_demo.html", {"request": request, "error": error})

@app.post("/demo/login")
async def handle_demo_login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db_conn: mysql.connector.connection.MySQLConnection = Depends(get_db_connection),
    serializer: URLSafeTimedSerializer = Depends(get_serializer)
):
    """处理演示用户的登录请求。"""
    user = local_auth_service.authenticate_user(db_conn, username, password)
    if not user:
        # 登录失败，重定向回登录页并带上错误提示
        return RedirectResponse(url="/demo/login?error=1", status_code=303)
    
    # 登录成功，设置会话cookie并重定向到聊天页面
    response = RedirectResponse(url="/demo/chat", status_code=303)
    session_data = {"user_id": user["id"], "username": user["username"], "real_name": user["real_name"]}
    session_cookie = serializer.dumps(session_data)
    response.set_cookie(key="demo_user_session", value=session_cookie, httponly=True, max_age=8 * 3600, samesite="lax")
    return response

@app.get("/demo/logout")
async def demo_logout():
    """处理演示用户退出登录。"""
    response = RedirectResponse(url="/demo/login", status_code=303)
    response.delete_cookie("demo_user_session")
    return response

@app.get("/demo/chat", response_class=HTMLResponse)
async def demo_chat_page(request: Request, user: dict = Depends(require_demo_login)):
    """显示演示聊天页面，此路由受登录保护。"""
    return templates.TemplateResponse("chat_demo.html", {
        "request": request,
        "user_id": user.get("user_id"),
        "real_name": user.get("real_name")
    })

@app.post("/demo/chat")
async def handle_demo_chat(
    request: Request,
    db_conn: mysql.connector.connection.MySQLConnection = Depends(get_db_connection),
    user: dict = Depends(require_demo_login)
):
    """处理来自聊天页面的请求，并流式返回Dify的响应。"""
    try:
        data = await request.json()
        query = data.get("query")
        # 从安全的会话中获取用户ID，而不是从请求体中获取
        user_id = user.get("user_id")

        if not query:
            raise HTTPException(status_code=400, detail="Query cannot be empty.")

        # 1. 获取用户画像
        profile_data = profile_generator.get_user_profile(db_conn, user_id)
        if "error" in profile_data:
            raise HTTPException(status_code=404, detail=f"获取用户画像失败: {profile_data['error']}")
        
        user_profile_description = profile_data.get("user_profile_description", "")

        # 2. 调用Dify API
        return await call_dify_stream(user_id, query, user_profile_description)

    except Exception as e:
        logger.error(f"演示聊天处理失败: {e}\n{traceback.format_exc()}")
        return JSONResponse(status_code=500, content={"detail": "服务器内部错误，请查看日志。"})

@app.get("/auth/user")
async def get_current_user_demo_endpoint():
    """获取当前用户信息（此为演示端点，非SSO认证）"""
    # 在实际环境中，这里应该从JWT token或session中获取用户信息
    return {
        "user_id": "user_001",
        "username": "张三",
        "email": "zhangsan@example.com",
        "authenticated": True,
        "timestamp": datetime.now().isoformat()
    }

# ==================== Production Login & Chat Routes ====================

@app.post("/auth/login")
async def login_for_access_token(
    username: str = Form(...),
    password: str = Form(...),
    db_conn: mysql.connector.connection.MySQLConnection = Depends(get_db_connection)
):
    """处理正式用户的登录请求，验证成功后返回JWT令牌。"""
    user = local_auth_service.authenticate_user(db_conn, username, password)
    if not user:
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    
    user_info_for_token = {"user_id": user["id"], "username": user["username"], "real_name": user["real_name"], "roles": ["student"]}
    access_token = create_access_token(user_info_for_token)
    return {"token": access_token, "user_id": user["id"]}

@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    """学生登录页面"""
    return templates.TemplateResponse("login.html", {"request": request})

@app.get("/chat", response_class=HTMLResponse)
async def chat_interface(request: Request):
    """智能体对话界面"""
    return templates.TemplateResponse("chat.html", {"request": request})

@app.post("/chat")
async def handle_chat(
    request: Request,
    db_conn: mysql.connector.connection.MySQLConnection = Depends(get_db_connection),
    current_user: dict = Depends(get_current_user)
):
    """处理来自主聊天界面的请求，此路由受JWT令牌保护。"""
    try:
        data = await request.json()
        query = data.get("query")
        user_id = current_user.get("user_id")

        if not query:
            raise HTTPException(status_code=400, detail="Query cannot be empty.")

        profile_data = profile_generator.get_user_profile(db_conn, user_id)
        if "error" in profile_data:
            raise HTTPException(status_code=404, detail=f"获取用户画像失败: {profile_data['error']}")
        
        user_profile_description = profile_data.get("user_profile_description", "")
        return await call_dify_stream(user_id, query, user_profile_description)
    except Exception as e:
        logger.error(f"主聊天处理失败: {e}\n{traceback.format_exc()}")
        return JSONResponse(status_code=500, content={"detail": "服务器内部错误，请查看日志。"})

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
