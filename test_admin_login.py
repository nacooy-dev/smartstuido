#!/usr/bin/env python3
"""
测试管理员登录功能
"""
import requests
import sys

def test_admin_login():
    base_url = "http://localhost:8000"
    
    # 创建会话以保持cookie
    session = requests.Session()
    
    print("1. 测试访问管理员登录页面...")
    response = session.get(f"{base_url}/admin/login")
    if response.status_code == 200:
        print("✅ 登录页面访问成功")
    else:
        print(f"❌ 登录页面访问失败: {response.status_code}")
        return False
    
    print("\n2. 测试管理员登录...")
    login_data = {
        "username": "admin",
        "password": "admin123"
    }
    
    print(f"发送登录数据: {login_data}")
    response = session.post(f"{base_url}/admin/login", data=login_data, allow_redirects=False)
    print(f"登录响应状态码: {response.status_code}")
    print(f"响应头: {dict(response.headers)}")
    
    if response.status_code == 303:
        location = response.headers.get('location')
        print(f"✅ 登录成功，收到重定向到: {location}")
        
        # 检查重定向位置
        if location == "/admin":
            print("✅ 重定向到正确的管理员页面")
        elif location == "/admin/login?error=1":
            print("❌ 重定向到错误页面，说明登录失败")
            return False
        
        # 检查是否设置了cookie
        if 'set-cookie' in response.headers:
            print(f"设置的Cookie: {response.headers['set-cookie']}")
        else:
            print("❌ 没有设置Cookie")
            
    else:
        print(f"❌ 登录失败: {response.status_code}")
        return False
    
    print("\n3. 测试访问管理员仪表板...")
    response = session.get(f"{base_url}/admin/", allow_redirects=False)
    print(f"仪表板访问状态码: {response.status_code}")
    
    if response.status_code == 200:
        print("✅ 管理员仪表板访问成功")
        print("页面内容预览:")
        print(response.text[:200] + "...")
        return True
    elif response.status_code == 303:
        print(f"❌ 被重定向到: {response.headers.get('location')}")
        print("这表明认证失败")
        return False
    else:
        print(f"❌ 访问失败: {response.status_code}")
        return False

if __name__ == "__main__":
    success = test_admin_login()
    sys.exit(0 if success else 1)