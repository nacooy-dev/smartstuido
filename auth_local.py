from passlib.context import CryptContext
import mysql.connector
from typing import Optional, Dict
import logging

# 设置密码哈希算法
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """验证明文密码和哈希密码是否匹配"""
    try:
        return pwd_context.verify(plain_password, hashed_password)
    except Exception as e:
        # This can happen if the hash is malformed or from a different scheme not configured in the context.
        logging.error(f"An exception occurred during password verification. This might indicate a malformed hash or a library issue. Error: {e}", exc_info=True)
        return False
 
def get_password_hash(password: str) -> str:
    """生成密码的哈希值"""
    return pwd_context.hash(password)

def get_user_from_db(db_conn: mysql.connector.connection.MySQLConnection, username: str) -> Optional[Dict]:
    """根据用户名从数据库获取用户信息"""
    cursor = db_conn.cursor(dictionary=True)
    cursor.execute("SELECT id, username, real_name, hashed_password FROM users WHERE username = %s", (username,))
    user = cursor.fetchone()
    cursor.close()
    return user

def authenticate_user(db_conn: mysql.connector.connection.MySQLConnection, username: str, password: str) -> Optional[Dict]:
    """验证用户凭据。成功则返回用户信息，失败则返回None。"""
    logging.info(f"[Auth] Attempting to authenticate user: '{username}'")
    user = get_user_from_db(db_conn, username)
    
    if not user:
        logging.warning(f"[Auth] Authentication failed: User '{username}' not found in database.")
        return None
    
    stored_hash = user.get("hashed_password")
    if not stored_hash:
        logging.error(f"[Auth] Authentication failed: User '{username}' found, but the 'hashed_password' field is empty. This is a critical data error.")
        return None

    logging.info(f"[Auth] Verifying password for user '{username}' against stored hash.")
    is_valid = verify_password(password, stored_hash)
    
    if not is_valid:
        logging.warning(f"[Auth] Authentication failed: Password mismatch for user '{username}'.")
        return None
        
    logging.info(f"[Auth] Authentication successful for user '{username}'.")
    return user