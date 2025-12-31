#!/usr/bin/env python3
"""
测试简化后的HydroMind界面
"""
import requests
import sys

def test_simple_interface():
    base_url = "http://localhost:8000"
    
    print("🧪 测试HydroMind简化界面...")
    print("=" * 40)
    
    # 测试页面列表
    pages = [
        ("/", "根页面（应重定向到登录）"),
        ("/login", "登录页面"),
    ]
    
    success_count = 0
    
    for path, description in pages:
        try:
            print(f"\n📄 测试 {description}...")
            response = requests.get(f"{base_url}{path}", allow_redirects=True)
            
            if response.status_code == 200:
                print(f"✅ {description} - 访问成功")
                
                # 检查页面内容
                content = response.text.lower()
                if "hydromind" in content or "水利大智" in content:
                    print(f"   ✓ 包含HydroMind相关内容")
                else:
                    print(f"   ⚠️ 页面内容可能不完整")
                
                success_count += 1
            else:
                print(f"❌ {description} - 状态码: {response.status_code}")
                
        except Exception as e:
            print(f"❌ {description} - 错误: {e}")
    
    print(f"\n" + "=" * 40)
    print(f"📊 测试结果: {success_count}/{len(pages)} 页面正常")
    
    return success_count == len(pages)

def test_login_flow():
    """测试登录流程"""
    print("\n🔐 测试登录流程...")
    
    session = requests.Session()
    base_url = "http://localhost:8000"
    
    try:
        # 1. 访问登录页面
        print("1. 访问登录页面...")
        response = session.get(f"{base_url}/login")
        if response.status_code == 200:
            print("✅ 登录页面访问成功")
        else:
            print(f"❌ 登录页面访问失败: {response.status_code}")
            return False
        
        # 2. 尝试登录
        print("2. 测试登录功能...")
        login_data = {
            "username": "zhangsan",
            "password": "password123"
        }
        
        response = session.post(f"{base_url}/login", data=login_data, allow_redirects=False)
        
        if response.status_code == 303:
            location = response.headers.get('location', '')
            if '/chat' in location:
                print("✅ 登录成功，正确重定向到聊天页面")
                return True
            elif 'error=1' in location:
                print("⚠️ 登录失败，用户名或密码错误")
                return False
            else:
                print(f"⚠️ 登录后重定向到: {location}")
                return True
        else:
            print(f"❌ 登录失败: {response.status_code}")
            return False
            
    except Exception as e:
        print(f"❌ 登录测试失败: {e}")
        return False

if __name__ == "__main__":
    try:
        # 测试界面访问
        interface_ok = test_simple_interface()
        
        # 测试登录流程
        login_ok = test_login_flow()
        
        if interface_ok and login_ok:
            print("\n🎉 所有测试通过！简化版HydroMind界面运行正常。")
            print("\n🚀 使用方式:")
            print("   1. 访问: http://localhost:8000/")
            print("   2. 使用演示账户登录:")
            print("      用户名: zhangsan, lixiaoming, liuyinghong")
            print("      密码: password123")
            print("   3. 开始对话")
        else:
            print("\n❌ 部分测试失败，请检查系统状态。")
            sys.exit(1)
            
    except Exception as e:
        print(f"\n💥 测试过程中发生错误: {e}")
        sys.exit(1)