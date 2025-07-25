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
from fastapi.templating import Jinja2Templates
import mysql.connector
from mysql.connector import pooling, Error
import json
import shutil
from dotenv import load_dotenv, set_key, dotenv_values
import traceback
import requests
from starlette.exceptions import HTTPException as StarletteHTTPException
from itsdangerous import URLSafeTimedSerializer, SignatureExpired, BadTimeSignature

# 导入身份认证模块
from auth_integration import get_current_user, get_optional_user, require_roles, create_access_token

# 导入本地认证模块 (用于演示)
import auth_local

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

def get_serializer():
    """Dependency to get the URLSafeTimedSerializer instance with the current secret key."""
    secret_key = os.getenv("SESSION_SECRET_KEY", "please_change_this_secret_key")
    return URLSafeTimedSerializer(secret_key)

# FastAPI应用实例
app = FastAPI(
    title="智能体个性化学习系统API",
    description="为Dify智能体提供用户画像查询服务，支持统一身份认证和多维度用户信息整合",
    version="1.3.5",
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

# 创建必要的目录
os.makedirs("static", exist_ok=True)
os.makedirs("templates", exist_ok=True)

# 静态文件和模板配置
app.mount("/static", StaticFiles(directory="static"), name="static")
app.mount("/public", StaticFiles(directory="public"), name="public")
templates = Jinja2Templates(directory="templates")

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

# 数据库连接管理
class DatabaseManager:
    _instance = None
    _pool = None  # 将连接池提升为类级别变量

    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            cls._instance = super(DatabaseManager, cls).__new__(cls, *args, **kwargs)
        return cls._instance

    @property
    def pool(self):
        """当首次访问pool属性时，才创建连接池"""
        if self._pool is None:
            logger.info("数据库连接池尚未初始化，正在尝试创建...")
            db_config_for_log = {
                "host": os.getenv("DB_HOST") or "localhost",
                "port": int(os.getenv("DB_PORT") or "3306"),
                "database": os.getenv("DB_NAME") or "intelligent_agent_db",
                "user": os.getenv("DB_USER") or "root",
            }
            try:
                self._pool = pooling.MySQLConnectionPool(
                    pool_name="smartstudio_pool",
                    pool_size=10,  # 根据您的负载调整
                    password=os.getenv("DB_PASSWORD") or "password",
                    charset='utf8mb4',
                    collation='utf8mb4_unicode_ci', # 关键修复：确保连接会话的编码与数据库一致，解决中文乱码问题
                    pool_reset_session=True, # 关键修复：防止从连接池中获取到过期的连接，提高稳定性
                    autocommit=True,
                    connect_timeout=5, # 添加连接超时
                    **db_config_for_log
                )
                logger.info("数据库连接池创建成功")
            except Error as e:
                logger.error(f"数据库连接池创建失败: {e}", exc_info=True)
                logger.error(f"使用的数据库配置 (密码已隐藏): {db_config_for_log}")
                # 不在这里抛出致命错误，而是让调用方处理
                raise
        return self._pool

db_manager = DatabaseManager()

# FastAPI依赖项：用于从连接池获取和释放数据库连接 (修复后的版本)
def get_db_connection():
    """FastAPI dependency to get a database connection from the pool."""
    try:
        connection = db_manager.pool.get_connection()
        yield connection
    except Error as e:
        logger.error(f"获取数据库连接失败（连接池可能创建失败或配置错误）: {e}")
        raise HTTPException(status_code=503, detail="数据库服务暂时不可用或配置错误")
    finally:
        if 'connection' in locals() and connection.is_connected():
            connection.close()


class UserProfileGenerator:
    """用户画像生成器"""
    
    def get_user_profile(self, db_conn: mysql.connector.connection.MySQLConnection, user_id: str) -> Dict[str, Any]:
        """获取完整的用户画像信息"""
        try:
            cursor = db_conn.cursor(dictionary=True)
            
            # 1. 一次性获取所有 "一" 端的数据 (users, student_profiles, learning_preferences)
            main_data_query = """
            SELECT 
                u.id, u.username, u.real_name, u.email, u.phone, u.gender, u.birth_date,
                sp.student_id, sp.grade_level, sp.major, sp.class_name, sp.enrollment_year, sp.current_semester, sp.academic_status,
                lp.learning_style, lp.preferred_pace, lp.preferred_time, lp.interaction_style, lp.feedback_preference
            FROM users u
            LEFT JOIN student_profiles sp ON u.id = sp.user_id
            LEFT JOIN learning_preferences lp ON u.id = lp.user_id
            WHERE u.id = %s
            """
            cursor.execute(main_data_query, (user_id,))
            main_data = cursor.fetchone()

            if not main_data:
                return {"error": "用户不存在"}

            # 分离数据
            basic_info_keys = ['id', 'username', 'real_name', 'email', 'phone', 'gender', 'birth_date']
            student_info_keys = ['student_id', 'grade_level', 'major', 'class_name', 'enrollment_year', 'current_semester', 'academic_status']
            preferences_keys = ['learning_style', 'preferred_pace', 'preferred_time', 'interaction_style', 'feedback_preference']

            basic_info = {k: main_data[k] for k in basic_info_keys if k in main_data}
            student_info = {k: main_data[k] for k in student_info_keys if main_data.get(k) is not None}
            preferences = {k: main_data[k] for k in preferences_keys if main_data.get(k) is not None}
            
            # 2. 分别获取所有 "多" 端的数据
            assessments = self._get_related_data(cursor, "learning_assessments", user_id, "assessment_date DESC")
            learning_records = self._get_related_data(cursor, "learning_records", user_id, "last_study_date DESC")
            interests = self._get_related_data(cursor, "user_interests", user_id, "interest_level DESC")
            personality = self._get_related_data(cursor, "personality_traits", user_id, "confidence_level DESC")
            
            # 生成格式化的用户画像描述
            profile_description = self._generate_profile_description({
                'basic_info': basic_info,
                'student_info': student_info,
                'assessments': assessments,
                'learning_records': learning_records,
                'interests': interests,
                'preferences': preferences,
                'personality': personality
            })
            
            return {
                "user_id": user_id,
                "user_profile_description": profile_description,
                "raw_data": {
                    "basic_info": basic_info or {},
                    "student_info": student_info or {},
                    "assessments": assessments,
                    "learning_records": learning_records,
                    "interests": interests,
                    "preferences": preferences or {},
                    "personality": personality
                }
            }
            
        except Error as e:
            logger.error(f"查询用户画像失败: {e}")
            raise HTTPException(status_code=500, detail="查询用户画像失败")
    
    def _get_related_data(self, cursor, table_name: str, user_id: str, order_by: Optional[str] = None):
        """通用函数，用于从关联表中获取数据"""
        query = f"SELECT * FROM {table_name} WHERE user_id = %s"
        if order_by:
            query += f" ORDER BY {order_by}"
        
        cursor.execute(query, (user_id,))
        return cursor.fetchall()

    def _generate_profile_description(self, data: Dict[str, Any]) -> str:
        """生成格式化的用户画像描述"""
        basic_info = data.get('basic_info', {})
        student_info = data.get('student_info', {})
        assessments = data.get('assessments', [])
        learning_records = data.get('learning_records', [])
        interests = data.get('interests', [])
        preferences = data.get('preferences', {})
        personality = data.get('personality', [])

        # 构建用户画像描述
        description_parts = []

        # 基本信息部分
        if basic_info:
            name = basic_info.get('real_name', '该用户')
            gender = basic_info.get('gender', '')
            age = self._calculate_age(basic_info.get('birth_date')) if basic_info.get('birth_date') else None

            basic_desc = f"用户姓名：{name}"
            if gender:
                basic_desc += f"，性别：{gender}"
            if age:
                basic_desc += f"，年龄：{age}岁"
            description_parts.append(basic_desc + "。")

        # 学生信息部分
        if student_info:
            student_desc = f"学生信息：{student_info.get('grade_level', '')}学生"
            if student_info.get('major'):
                student_desc += f"，专业为{student_info.get('major')}"
            if student_info.get('class_name'):
                student_desc += f"，就读于{student_info.get('class_name')}"
            description_parts.append(student_desc + "。")

        # 学习能力评估部分
        if assessments:
            assessment_desc = "学习能力评估："
            strong_subjects = []
            weak_subjects = []

            for assessment in assessments[:3]:  # 取最近3个评估
                subject = assessment.get('subject', '')
                level = assessment.get('skill_level', '')
                score = assessment.get('assessment_score', 0)

                if score >= 80:
                    strong_subjects.append(f"{subject}({level})")
                elif score < 70:
                    weak_subjects.append(f"{subject}({level})")

            if strong_subjects:
                assessment_desc += f"擅长{', '.join(strong_subjects)}"
            if weak_subjects:
                if strong_subjects:
                    assessment_desc += f"，需要加强{', '.join(weak_subjects)}"
                else:
                    assessment_desc += f"需要加强{', '.join(weak_subjects)}"

            description_parts.append(assessment_desc + "。")

        # 学习记录部分
        if learning_records:
            current_courses = []
            for record in learning_records[:3]:  # 取最近3门课程
                course_name = record.get('course_name', '')
                completion_rate = record.get('completion_rate', 0)
                progress = record.get('current_progress', '')

                if completion_rate > 0:
                    current_courses.append(f"{course_name}(完成度{completion_rate}%)")

            if current_courses:
                learning_desc = f"当前学习课程：{', '.join(current_courses)}"
                description_parts.append(learning_desc + "。")

        # 兴趣偏好部分
        if interests:
            high_interests = [interest.get('interest_name', '')
                            for interest in interests
                            if interest.get('interest_level', 0) >= 4][:5]

            if high_interests:
                interest_desc = f"兴趣爱好：对{', '.join(high_interests)}特别感兴趣"
                description_parts.append(interest_desc + "。")

        # 学习偏好部分
        if preferences:
            pref_desc = "学习偏好："
            learning_style = preferences.get('learning_style', '')
            preferred_pace = preferences.get('preferred_pace', '')
            interaction_style = preferences.get('interaction_style', '')

            style_map = {
                'visual': '视觉学习者',
                'auditory': '听觉学习者',
                'kinesthetic': '动手实践者',
                'reading': '阅读学习者'
            }

            pace_map = {
                'slow': '喜欢慢节奏学习',
                'normal': '适应正常节奏',
                'fast': '喜欢快节奏学习'
            }

            interaction_map = {
                'formal': '偏好正式的交流方式',
                'casual': '喜欢轻松的交流氛围',
                'encouraging': '需要鼓励和支持'
            }

            pref_parts = []
            if learning_style in style_map:
                pref_parts.append(style_map[learning_style])
            if preferred_pace in pace_map:
                pref_parts.append(pace_map[preferred_pace])
            if interaction_style in interaction_map:
                pref_parts.append(interaction_map[interaction_style])

            if pref_parts:
                pref_desc += '，'.join(pref_parts)
                description_parts.append(pref_desc + "。")

        # 个性特征部分
        if personality:
            personality_desc = "个性特征："
            traits = []
            for trait in personality[:3]:  # 取置信度最高的3个特征
                trait_name = trait.get('trait_name', '')
                trait_value = trait.get('trait_value', '')
                if trait_name and trait_value:
                    traits.append(f"{trait_name}方面{trait_value}")

            if traits:
                personality_desc += '；'.join(traits)
                description_parts.append(personality_desc + "。")

        # 组合所有描述
        full_description = '\n'.join(description_parts)

        # 添加指导建议
        guidance = self._generate_guidance_suggestions(data)
        if guidance:
            full_description += f"\n\n教学建议：{guidance}"

        return full_description

    def _calculate_age(self, birth_date) -> Optional[int]:
        """计算年龄"""
        if not birth_date:
            return None
        try:
            today = datetime.now().date()
            return today.year - birth_date.year - ((today.month, today.day) < (birth_date.month, birth_date.day))
        except:
            return None

    def _generate_guidance_suggestions(self, data: Dict[str, Any]) -> str:
        """生成教学指导建议"""
        suggestions = []

        # 基于学习偏好的建议
        preferences = data.get('preferences', {})
        if preferences:
            learning_style = preferences.get('learning_style', '')
            if learning_style == 'visual':
                suggestions.append("多使用图表、图像和视觉化工具进行教学")
            elif learning_style == 'auditory':
                suggestions.append("可以通过讲解、讨论和音频材料进行教学")
            elif learning_style == 'kinesthetic':
                suggestions.append("安排更多实践操作和动手练习")
            elif learning_style == 'reading':
                suggestions.append("提供详细的文字资料和阅读材料")

        # 基于学习能力的建议
        assessments = data.get('assessments', [])
        if assessments:
            weak_areas = [a.get('subject') for a in assessments if a.get('assessment_score', 0) < 70]
            if weak_areas:
                suggestions.append(f"重点关注{', '.join(weak_areas[:2])}等薄弱环节")

        # 基于个性特征的建议
        personality = data.get('personality', [])
        for trait in personality:
            trait_name = trait.get('trait_name', '')
            trait_value = trait.get('trait_value', '')
            if '自信心不足' in trait_value:
                suggestions.append("多给予鼓励和正面反馈，建立学习自信心")
            elif '追求完美' in trait_value:
                suggestions.append("引导其接受渐进式学习，避免完美主义压力")

        return '；'.join(suggestions[:3]) if suggestions else ""

# 创建用户画像生成器实例
profile_generator = UserProfileGenerator()

async def _call_dify_stream(user_id: str, query: str, user_profile_description: str):
    """
    Helper function to call Dify's streaming API and return the response.
    It processes the entire workflow stream and yields a single event 
    with the final answer.
    """

    def stream_processor():
        try:
            dify_api_url = os.getenv("DIFY_API_URL")
            dify_api_key = os.getenv("DIFY_API_KEY")
            dify_app_type = os.getenv("DIFY_APP_TYPE") or "chat"

            logger.info(f"[Dify Call] Initializing stream for user '{user_id}'. Type: {dify_app_type}")

            if not dify_api_url or not dify_api_key:
                logger.error("[Dify Call] Dify API URL or Key is not configured.")
                error_payload = json.dumps({"event": "error", "message": "Dify API配置不完整", "details": "请联系管理员在后台 /config 页面中设置Dify API URL和Key。"})
                yield f"data: {error_payload}\n\n"
                return

            headers = {'Authorization': f'Bearer {dify_api_key}', 'Content-Type': 'application/json'}

            if dify_app_type == 'workflow':
                dify_endpoint = f"{dify_api_url}/workflows/run"
                payload = {"inputs": {"user_profile": user_profile_description, "query": query}, "user": user_id, "response_mode": "streaming"}
            else: # default to chat
                dify_endpoint = f"{dify_api_url}/chat-messages"
                payload = {"inputs": {}, "query": query, "user": user_id, "response_mode": "streaming"}

            logger.info(f"[Dify Call] Sending request to Dify endpoint: {dify_endpoint}")

            final_answer = None

            with requests.post(dify_endpoint, headers=headers, json=payload, stream=True, timeout=60) as r:
                logger.info(f"[Dify Call] Received response from Dify with status code: {r.status_code}")
                if r.status_code != 200:
                    error_content = r.text
                    logger.error(f"[Dify Call] Dify API returned an error: {error_content}")
                    error_payload = json.dumps({"event": "error", "message": f"Dify API返回错误 {r.status_code}", "details": error_content})
                    yield f"data: {error_payload}\n\n"
                    return

                logger.info("[Dify Call] Connection successful. Processing stream to find final answer...")
                for line in r.iter_lines():
                    if line:
                        decoded_line = line.decode('utf-8')
                        if decoded_line.startswith('data:'):
                            try:
                                data_str = decoded_line[len('data:'):].strip()
                                if data_str and data_str != '[DONE]':
                                    event_data = json.loads(data_str)
                                    if event_data.get('event') == 'workflow_finished' and final_answer is None:
                                        outputs = event_data.get('data', {}).get('outputs', {})
                                        # 按偏好顺序查找常见的输出变量名
                                        possible_keys = ['answer', 'text', 'result', 'output']
                                        for key in possible_keys:
                                            if key in outputs and outputs[key]:
                                                final_answer = outputs[key]
                                                logger.info(f"[Dify Call] Successfully extracted final answer from output variable '{key}'.")
                                                break  # 找到后退出内层循环
                                        
                                        if final_answer is not None:
                                            break # 找到答案后退出外层循环
                            except json.JSONDecodeError:
                                logger.warning(f"[Dify Call] Could not parse JSON from Dify event: {decoded_line}")
                                continue
            
            if final_answer is not None:
                logger.info(f"[Dify Call] Original answer from workflow: {final_answer[:150]}...")
                # Clean the answer to remove <think> blocks
                cleaned_answer = re.sub(r"<think>.*?</think>", "", final_answer, flags=re.DOTALL).strip()
                logger.info(f"[Dify Call] Cleaned answer to be sent: {cleaned_answer[:150]}...")
                final_payload = json.dumps({"event": "final_answer", "data": cleaned_answer})
                logger.info(f"[Dify Call] Sending final answer to client.")
                yield f"data: {final_payload}\n\n"
            else:
                logger.error("[Dify Call] Workflow finished but no 'answer' field was found in the output.")
                error_payload = json.dumps({"event": "error", "message": "未能从工作流中提取到最终答案", "details": "工作流已结束，但返回的数据中不包含 'answer' 字段。请检查Dify工作流的输出变量设置。"})
                yield f"data: {error_payload}\n\n"

        except Exception as e:
            tb_str = traceback.format_exc()
            logger.error(f"[Dify Call] An unexpected error occurred: {e}\n{tb_str}")
            error_payload = json.dumps({"event": "error", "message": "服务器内部发生意外错误", "details": str(e)})
            yield f"data: {error_payload}\n\n"

    return StreamingResponse(stream_processor(), media_type="text/event-stream")

# API端点定义

@app.get("/", response_class=HTMLResponse)
async def root():
    """生产环境根路径。未来将重定向到SSO，当前重定向到本地登录页面。"""
    return RedirectResponse(url="/login")

@app.get("/demo", response_class=HTMLResponse)
async def demo_root(request: Request):
    """演示环境欢迎页面，提供所有演示功能的入口。"""
    return templates.TemplateResponse("welcome_demo.html", {"request": request, "version": "1.3.5"})

@app.get('/favicon.ico', include_in_schema=False)
async def favicon():
    """Provide a favicon to prevent 404 errors in logs."""
    return Response(status_code=204)

@app.get("/health")
async def health_check(db_conn: mysql.connector.connection.MySQLConnection = Depends(get_db_connection)):
    """健康检查端点"""
    db_status = "healthy" if db_conn and db_conn.is_connected() else "unhealthy"

    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "database": db_status,
        "version": "1.3.5"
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

# ==================== 自定义异常和处理器 ====================

class AdminLoginRequired(Exception):
    """自定义异常，用于表示需要管理员登录"""
    pass

@app.exception_handler(AdminLoginRequired)
async def admin_login_required_handler(request: Request, exc: AdminLoginRequired):
    """捕获AdminLoginRequired异常并重定向到登录页面"""
    response = RedirectResponse(url="/admin/login", status_code=303)
    # 清除任何可能存在的无效cookie
    response.delete_cookie("admin_session")
    return response

# ==================== 管理员认证依赖 ====================

async def require_admin_login(request: Request, serializer: URLSafeTimedSerializer = Depends(get_serializer)):
    """FastAPI依赖项，验证管理员会话，如果无效则抛出异常"""
    logger.info(f"Verifying admin access for path: {request.url.path}")
    session_cookie = request.cookies.get("admin_session")
    if not session_cookie:
        logger.warning("Admin session cookie not found. Redirecting to login page.")
        raise AdminLoginRequired()
    try:
        # 验证会话，有效期为1小时 (3600秒)
        data = serializer.loads(session_cookie, max_age=3600)
        logger.info(f"Admin session is valid for user: {data.get('username')}")
        return data
    except (SignatureExpired, BadTimeSignature) as e:
        logger.warning(f"Admin session cookie is invalid or expired: {e}. Redirecting to login page.")
        raise AdminLoginRequired()

# ==================== 配置界面路由 ====================

@app.get("/config", response_class=HTMLResponse)
async def config_interface(user: dict = Depends(require_admin_login)):
    """配置界面"""
    # 读取静态HTML文件内容
    try:
        with open("config.html", "r", encoding="utf-8") as f:
            html_content = f.read()
        return HTMLResponse(content=html_content)
    except FileNotFoundError:
        return HTMLResponse(content="""
        <html>
        <head><title>配置界面</title></head>
        <body>
        <h1>配置界面文件未找到</h1>
        <p>请确保 config.html 文件存在于项目根目录</p>
        </body>
        </html>
        """, status_code=404)

@app.get("/api/config")
async def get_config_values(user: dict = Depends(require_admin_login)):
    """获取当前配置值以填充前端表单"""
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

@app.post("/api/config")
async def save_config(request: Request, user: dict = Depends(require_admin_login)):
    """保存配置到.env文件"""
    try:
        form_data = await request.form()
        env_file_path = ".env"

        # 确保.env文件存在，如果不存在则从模板创建
        if not os.path.exists(env_file_path):
            shutil.copy(".env.example", env_file_path)

        for key, value in form_data.items():
            # 优化：只有在提供了新密码时才更新
            if key.upper() == "ADMIN_PASSWORD" and not value:
                continue
            # 使用set_key来安全地更新或添加键值对
            set_key(env_file_path, key.upper(), value)
        
        # 关键修复：强制重新加载.env文件到当前环境中
        load_dotenv(override=True)
        # 关键修复：重置数据库连接池，以便下次请求时使用新配置
        db_manager._pool = None
        logger.info("数据库连接池已重置，将在下次请求时使用新配置。")

        logger.info("配置已成功保存到 .env 文件。")
        return JSONResponse(
            status_code=200,
            content={
                "status": "success",
                "message": "配置已成功保存并重新加载。数据库连接将在下次使用时更新。"
            }
        )
    except Exception as e:
        logger.error(f"保存配置失败: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"保存配置失败: {str(e)}"
        )

# ==================== 管理后台路由 ====================

@app.get("/admin", response_class=HTMLResponse)
async def admin_dashboard(user: dict = Depends(require_admin_login)):
    """系统管理后台"""
    return templates.TemplateResponse("admin_dashboard.html", {"request": request, "version": "1.3.5"})

@app.get("/admin/login", response_class=HTMLResponse)
async def admin_login_page(request: Request, error: Optional[str] = None):
    """显示管理员登录页面"""
    return templates.TemplateResponse("admin_login.html", {"request": request, "error": error})

@app.post("/admin/login")
async def handle_admin_login(username: str = Form(...), password: str = Form(...), serializer: URLSafeTimedSerializer = Depends(get_serializer)):
    """处理管理员登录请求"""
    admin_user = os.getenv("ADMIN_USERNAME") or "admin"
    admin_pass = os.getenv("ADMIN_PASSWORD") or "admin"

    logger.info(f"Admin login attempt for user: '{username}'")

    if username == admin_user and password == admin_pass:
        logger.info(f"Admin login successful for user: '{username}'")
        response = RedirectResponse(url="/admin", status_code=303)
        session_data = {"username": username}
        session_cookie = serializer.dumps(session_data)
        response.set_cookie(key="admin_session", value=session_cookie, httponly=True, max_age=3600, samesite="lax")
        return response
    else:
        logger.warning(f"Admin login failed for user: '{username}'. Password match failed.")
        # 登录失败，重定向回登录页并带上错误提示
        return RedirectResponse(url="/admin/login?error=1", status_code=303)

@app.get("/admin/logout")
async def admin_logout():
    """处理管理员退出登录"""
    response = RedirectResponse(url="/admin/login", status_code=303)
    response.delete_cookie("admin_session")
    return response

# ==================== Dify Test Interface ====================

@app.get("/dify-test", response_class=HTMLResponse)
async def dify_test_page(user: dict = Depends(require_admin_login)):
    """提供一个专门用于测试Dify对接的页面"""
    try:
        with open("dify_test.html", "r", encoding="utf-8") as f:
            html_content = f.read()
        return HTMLResponse(content=html_content)
    except FileNotFoundError:
        return HTMLResponse(content="<h1>错误：dify_test.html 文件未找到</h1>", status_code=404)

@app.post("/test-dify")
async def handle_dify_test(
    request: Request,
    db_conn: mysql.connector.connection.MySQLConnection = Depends(get_db_connection),
    user: dict = Depends(require_admin_login)
):
    """处理Dify对接测试请求，并流式返回结果"""
    try:
        data = await request.json()
        user_id = data.get("user_id")
        query = data.get("query")
        logger.info(f"[Dify Test] 收到测试请求, user_id: '{user_id}', query: '{query}'")

        if not user_id or not query:
            raise HTTPException(status_code=400, detail="user_id 和 query 不能为空")

        # 1. 获取用户画像
        logger.info(f"[Dify Test] 获取用户 '{user_id}' 的画像...")
        profile_data = profile_generator.get_user_profile(db_conn, user_id)
        if "error" in profile_data:
            raise HTTPException(status_code=404, detail=f"获取用户画像失败: {profile_data['error']}")
        
        user_profile_description = profile_data.get("user_profile_description", "")
        logger.info(f"[Dify Test] 用户画像获取成功, 长度: {len(user_profile_description)} 字符")

        # 2. 调用Dify API
        return await _call_dify_stream(user_id, query, user_profile_description)

    except Exception as e:
        tb_str = traceback.format_exc()
        logger.error(f"[Dify Test] 测试过程中发生意外错误: {e}\n{tb_str}")
        return JSONResponse(status_code=500, content={"detail": "测试失败: 服务器内部错误，请查看日志。"})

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
    user = auth_local.authenticate_user(db_conn, username, password)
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
        return await _call_dify_stream(user_id, query, user_profile_description)

    except Exception as e:
        logger.error(f"演示聊天处理失败: {e}\n{traceback.format_exc()}")
        return JSONResponse(status_code=500, content={"detail": "服务器内部错误，请查看日志。"})

# ==================== Direct Demo (No Login) ====================

@app.get("/demo/direct-chat", response_class=HTMLResponse)
async def direct_chat_page(request: Request):
    """显示一个无需登录的、直接以李晓明身份进行问答的演示页面。"""
    return templates.TemplateResponse("chat_direct_demo.html", {"request": request})

@app.post("/demo/direct-chat-api")
async def handle_direct_chat(
    request: Request,
    db_conn: mysql.connector.connection.MySQLConnection = Depends(get_db_connection)
):
    """处理来自直接演示页面的聊天请求。"""
    try:
        data = await request.json()
        query = data.get("query")
        user_id = "lixiaoming"  # Hardcoded user

        if not query:
            raise HTTPException(status_code=400, detail="Query cannot be empty.")

        # 1. 获取用户画像
        profile_data = profile_generator.get_user_profile(db_conn, user_id)
        if "error" in profile_data:
            raise HTTPException(status_code=404, detail=f"获取用户画像失败: {profile_data['error']}")
        
        user_profile_description = profile_data.get("user_profile_description", "")

        # 2. 调用Dify API
        return await _call_dify_stream(user_id, query, user_profile_description)

    except Exception as e:
        logger.error(f"直接演示聊天处理失败: {e}\n{traceback.format_exc()}")
        return JSONResponse(status_code=500, content={"detail": "服务器内部错误，请查看日志。"})

@app.get("/demo/direct-chat/zhang", response_class=HTMLResponse)
async def direct_chat_page_zhang(request: Request):
    """显示一个无需登录的、直接以张博帅身份进行问答的演示页面。"""
    return templates.TemplateResponse("chat_direct_demo_zhang.html", {"request": request})

@app.post("/demo/direct-chat-api/zhang")
async def handle_direct_chat_zhang(
    request: Request,
    db_conn: mysql.connector.connection.MySQLConnection = Depends(get_db_connection)
):
    """处理来自张博帅直接演示页面的聊天请求。"""
    try:
        data = await request.json()
        query = data.get("query")
        user_id = "zhangboshuai"  # Hardcoded user

        if not query:
            raise HTTPException(status_code=400, detail="Query cannot be empty.")

        # 1. 获取用户画像
        profile_data = profile_generator.get_user_profile(db_conn, user_id)
        if "error" in profile_data:
            raise HTTPException(status_code=404, detail=f"获取用户画像失败: {profile_data['error']}")
        
        user_profile_description = profile_data.get("user_profile_description", "")

        # 2. 调用Dify API
        return await _call_dify_stream(user_id, query, user_profile_description)

    except Exception as e:
        logger.error(f"直接演示聊天处理失败 (张博帅): {e}\n{traceback.format_exc()}")
        return JSONResponse(status_code=500, content={"detail": "服务器内部错误，请查看日志。"})

@app.get("/demo/direct-chat/liu", response_class=HTMLResponse)
async def direct_chat_page_liu(request: Request):
    """显示一个无需登录的、直接以刘英红身份进行问答的演示页面。"""
    return templates.TemplateResponse("chat_direct_demo_liu.html", {"request": request})

@app.post("/demo/direct-chat-api/liu")
async def handle_direct_chat_liu(
    request: Request,
    db_conn: mysql.connector.connection.MySQLConnection = Depends(get_db_connection)
):
    """处理来自刘英红直接演示页面的聊天请求。"""
    try:
        data = await request.json()
        query = data.get("query")
        user_id = "liuyinghong"  # Hardcoded user

        if not query:
            raise HTTPException(status_code=400, detail="Query cannot be empty.")

        # 1. 获取用户画像
        profile_data = profile_generator.get_user_profile(db_conn, user_id)
        if "error" in profile_data:
            raise HTTPException(status_code=404, detail=f"获取用户画像失败: {profile_data['error']}")
        
        user_profile_description = profile_data.get("user_profile_description", "")

        # 2. 调用Dify API
        return await _call_dify_stream(user_id, query, user_profile_description)

    except Exception as e:
        logger.error(f"直接演示聊天处理失败 (刘英红): {e}\n{traceback.format_exc()}")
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

@app.post("/auth/login")
async def login_for_access_token(
    username: str = Form(...),
    password: str = Form(...),
    db_conn: mysql.connector.connection.MySQLConnection = Depends(get_db_connection)
):
    """处理正式用户的登录请求，验证成功后返回JWT令牌。"""
    user = auth_local.authenticate_user(db_conn, username, password)
    if not user:
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    
    user_info_for_token = {"user_id": user["id"], "username": user["username"], "real_name": user["real_name"], "roles": ["student"]}
    access_token = create_access_token(user_info_for_token)
    return {"token": access_token, "user_id": user["id"]}

@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    """学生登录页面"""
    return templates.TemplateResponse("login.html", {"request": request})

# ==================== 智能体对话界面路由 ====================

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
        # 从JWT令牌中获取用户ID，确保安全
        user_id = current_user.get("user_id")

        if not query:
            raise HTTPException(status_code=400, detail="Query cannot be empty.")

        # 1. 获取用户画像
        profile_data = profile_generator.get_user_profile(db_conn, user_id)
        if "error" in profile_data:
            raise HTTPException(status_code=404, detail=f"获取用户画像失败: {profile_data['error']}")
        
        user_profile_description = profile_data.get("user_profile_description", "")

        # 2. 调用Dify API
        return await _call_dify_stream(user_id, query, user_profile_description)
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
