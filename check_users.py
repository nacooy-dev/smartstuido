#!/usr/bin/env python3
"""
检查数据库中的用户信息
"""
import os
import mysql.connector
from dotenv import dotenv_values

# 加载环境变量
env_vars = dotenv_values(".env")
if env_vars:
    os.environ.update(env_vars)

def check_users():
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
        cursor = conn.cursor(dictionary=True)
        
        # 查询所有用户
        cursor.execute("SELECT id, username, real_name FROM users")
        users = cursor.fetchall()
        
        print(f"找到 {len(users)} 个用户:")
        for user in users:
            print(f"  - ID: {user['id']}, Username: {user['username']}, Real Name: {user['real_name']}")
        
        # 检查特定演示用户
        demo_users = ['zhangsan', 'lisi', 'wangwu']
        print("\n检查演示用户:")
        for demo_user in demo_users:
            cursor.execute("SELECT id, username, real_name FROM users WHERE username = %s", (demo_user,))
            user = cursor.fetchone()
            if user:
                print(f"  ✓ 用户 {demo_user} 存在: {user}")
            else:
                print(f"  ✗ 用户 {demo_user} 不存在")
        
        cursor.close()
        conn.close()
        
    except mysql.connector.Error as err:
        print(f"数据库错误: {err}")
    except Exception as e:
        print(f"其他错误: {e}")

if __name__ == "__main__":
    check_users()