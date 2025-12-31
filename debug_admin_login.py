#!/usr/bin/env python3
"""
调试管理员登录问题
"""
import os
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

print("=== 调试管理员登录配置 ===")
print(f"环境变量 ADMIN_USERNAME: {repr(os.getenv('ADMIN_USERNAME'))}")
print(f"环境变量 ADMIN_PASSWORD: {repr(os.getenv('ADMIN_PASSWORD'))}")

# 模拟登录逻辑
admin_user = os.getenv("ADMIN_USERNAME", "admin")
admin_pass = os.getenv("ADMIN_PASSWORD", "admin")

print(f"\n实际使用的用户名: {repr(admin_user)}")
print(f"实际使用的密码: {repr(admin_pass)}")

# 测试不同的密码组合
test_cases = [
    ("admin", "admin"),
    ("admin", "admin123"),
]

print("\n=== 测试登录组合 ===")
for test_user, test_pass in test_cases:
    result = (test_user == admin_user and test_pass == admin_pass)
    status = "✅ 成功" if result else "❌ 失败"
    print(f"用户名: {test_user}, 密码: {test_pass} -> {status}")