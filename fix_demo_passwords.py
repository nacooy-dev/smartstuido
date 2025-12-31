#!/usr/bin/env python3
"""
修复演示用户密码哈希值的脚本
用于解决数据库中演示用户密码哈希值不正确的问题
"""

import os
import mysql.connector
from dotenv import dotenv_values

def fix_demo_passwords():
    """修复演示用户的密码哈希值"""
    env_vars = dotenv_values('.env')
    if env_vars:
        os.environ.update(env_vars)

    db_config = {
        'host': os.getenv('DB_HOST') or 'localhost',
        'port': int(os.getenv('DB_PORT') or '3306'),
        'database': os.getenv('DB_NAME') or 'intelligent_agent_db',
        'user': os.getenv('DB_USER') or 'root',
        'password': os.getenv('DB_PASSWORD') or '',
        'charset': 'utf8mb4',
        'collation': 'utf8mb4_unicode_ci'
    }

    # 正确的密码哈希值（对应密码 '123456'）
    correct_hash = '$2b$12$Aleuk2fwx.epTMREy1eVQeuB0Xs/40xy8F/zEShRhEjbodU3nBzt6'

    try:
        conn = mysql.connector.connect(**db_config)
        cursor = conn.cursor()

        # 要修复的用户
        demo_users = ['lixiaoming', 'liuyinghong']

        print("正在修复演示用户密码...")
        
        for username in demo_users:
            # 检查用户是否存在
            cursor.execute('SELECT id, username FROM users WHERE username = %s', (username,))
            user = cursor.fetchone()
            
            if user:
                # 更新密码哈希
                cursor.execute(
                    'UPDATE users SET hashed_password = %s WHERE username = %s',
                    (correct_hash, username)
                )
                print(f"✓ 已修复用户 {username} 的密码")
            else:
                print(f"✗ 用户 {username} 不存在")

        conn.commit()
        cursor.close()
        conn.close()
        
        print("演示用户密码修复完成！")
        
    except mysql.connector.Error as e:
        print(f"数据库错误: {e}")
        return False
    except Exception as e:
        print(f"修复过程中出现错误: {e}")
        return False
    
    return True

if __name__ == "__main__":
    fix_demo_passwords()