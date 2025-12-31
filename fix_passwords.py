#!/usr/bin/env python3
"""
修复数据库中的用户密码哈希值
"""
import os
import mysql.connector
from dotenv import dotenv_values
from passlib.context import CryptContext

# 设置密码哈希算法上下文
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def fix_passwords():
    # 加载环境变量
    env_vars = dotenv_values(".env")
    if env_vars:
        os.environ.update(env_vars)

    try:
        # 创建数据库连接
        db_config = {
            'host': os.getenv("DB_HOST") or "localhost",
            'port': int(os.getenv("DB_PORT") or "3306"),
            'database': os.getenv("DB_NAME") or "intelligent_agent_db",
            'user': os.getenv("DB_USER") or "root",
            'password': os.getenv("DB_PASSWORD") or "",
            'charset': 'utf8mb4',
            'collation': 'utf8mb4_unicode_ci'
        }
        
        print(f"尝试连接到数据库: {db_config['host']}:{db_config['port']}/{db_config['database']}")
        conn = mysql.connector.connect(**db_config)
        cursor = conn.cursor()
        
        # 生成正确的密码哈希值
        correct_password_hash = pwd_context.hash("123456")
        print(f"生成的正确密码哈希: {correct_password_hash[:30]}...")
        
        # 需要修复的用户
        users_to_fix = ['lixiaoming', 'liuyinghong']
        
        for username in users_to_fix:
            # 检查当前哈希值
            check_cursor = conn.cursor(dictionary=True)
            check_cursor.execute("SELECT id, username, hashed_password FROM users WHERE username = %s", (username,))
            user = check_cursor.fetchone()
            
            if user:
                print(f"用户 {username} 当前哈希: {user['hashed_password'][:30]}...")
                
                # 更新哈希值
                cursor.execute(
                    "UPDATE users SET hashed_password = %s WHERE username = %s",
                    (correct_password_hash, username)
                )
                conn.commit()
                
                print(f"✓ 已修复用户 {username} 的密码哈希")
            else:
                print(f"✗ 用户 {username} 不存在")
            
            check_cursor.close()
        
        # 验证修复结果
        print("\n验证修复结果:")
        for username in users_to_fix:
            check_cursor = conn.cursor(dictionary=True)
            check_cursor.execute("SELECT id, username, hashed_password FROM users WHERE username = %s", (username,))
            user = check_cursor.fetchone()
            
            if user:
                # 验证密码
                is_valid = pwd_context.verify("123456", user['hashed_password'])
                print(f"  用户 {username}: 密码验证 {'✓' if is_valid else '✗'}")
            
            check_cursor.close()
        
        cursor.close()
        conn.close()
        print("\n密码修复完成！")
        
    except mysql.connector.Error as err:
        print(f"数据库错误: {err}")
    except Exception as e:
        print(f"其他错误: {e}")

if __name__ == "__main__":
    fix_passwords()