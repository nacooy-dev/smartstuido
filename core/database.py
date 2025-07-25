import os
import logging
import mysql.connector
from mysql.connector import pooling, Error
from fastapi import HTTPException

logger = logging.getLogger(__name__)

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
                    password=os.getenv("DB_PASSWORD", ""), # 关键修复：默认密码为空字符串，以匹配容器内MySQL的默认配置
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
                raise
        return self._pool

db_manager = DatabaseManager()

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