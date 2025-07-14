#!/usr/bin/env python3
"""
生成用于API测试的JWT令牌
"""

import os
from datetime import datetime, timedelta
import jwt
from dotenv import load_dotenv

# 加载.env文件中的环境变量
load_dotenv()

# --- 配置 ---
# 确保这些值与您在 main.py 和 auth_integration.py 中使用的值一致
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "your-jwt-secret-key")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")

# --- 为指定用户创建令牌 ---

# 定义要包含在令牌中的用户信息 (payload)
user_payload = {
    "user_id": "lixiaoming",
    "username": "lixiaoming",
    "real_name": "李晓明",
    "email": "lixiaoming@example.com",
    "roles": ["student"],
    "exp": datetime.utcnow() + timedelta(hours=1)  # 设置1小时后过期
}

# 生成JWT令牌
token = jwt.encode(user_payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)

print("--- JWT 测试令牌生成器 ---")
print("\n✅ 成功为用户 'lixiaoming' 生成令牌。请在API请求的 Authorization Header 中使用它 (Bearer <token>)。\n")
print(token)
print(f'\n🚀 测试命令示例:\ncurl -X GET http://localhost:8000/profile/me -H "Authorization: Bearer {token}" | jq\n')