#!/usr/bin/env python3
"""
性能测试脚本 - 测试API响应时间
"""
import time
import requests
import json
import sys

def test_api_performance():
    base_url = "http://localhost:8000"
    api_key = "dify-agent-secret-key-2024"
    
    print("🚀 开始性能测试...")
    print("=" * 50)
    
    # 1. 测试健康检查
    print("1. 测试健康检查API...")
    start_time = time.time()
    response = requests.get(f"{base_url}/health")
    health_time = time.time() - start_time
    
    if response.status_code == 200:
        print(f"✅ 健康检查成功 - 响应时间: {health_time:.3f}秒")
    else:
        print(f"❌ 健康检查失败: {response.status_code}")
        return False
    
    # 2. 测试用户画像查询
    print("\n2. 测试用户画像查询API...")
    start_time = time.time()
    headers = {"X-API-Key": api_key}
    response = requests.get(f"{base_url}/get_user_profile?user_id=user_001", headers=headers)
    profile_time = time.time() - start_time
    
    if response.status_code == 200:
        data = response.json()
        profile_length = len(data.get('user_profile_description', ''))
        print(f"✅ 用户画像查询成功 - 响应时间: {profile_time:.3f}秒")
        print(f"   画像描述长度: {profile_length} 字符")
    else:
        print(f"❌ 用户画像查询失败: {response.status_code}")
        return False
    
    # 3. 测试批量查询
    print("\n3. 测试批量用户画像查询...")
    start_time = time.time()
    batch_data = ["user_001", "lixiaoming", "liuyinghong"]
    response = requests.post(f"{base_url}/batch_user_profiles", 
                           headers=headers, 
                           json=batch_data)
    batch_time = time.time() - start_time
    
    if response.status_code == 200:
        data = response.json()
        success_count = data.get('success_count', 0)
        total_count = data.get('total_count', 0)
        print(f"✅ 批量查询成功 - 响应时间: {batch_time:.3f}秒")
        print(f"   成功查询: {success_count}/{total_count} 个用户")
    else:
        print(f"❌ 批量查询失败: {response.status_code}")
        return False
    
    # 4. 性能总结
    print("\n" + "=" * 50)
    print("📊 性能测试总结:")
    print(f"   健康检查: {health_time:.3f}秒")
    print(f"   用户画像查询: {profile_time:.3f}秒")
    print(f"   批量查询(3个用户): {batch_time:.3f}秒")
    print(f"   平均单用户查询: {batch_time/3:.3f}秒")
    
    # 性能评估
    if profile_time < 0.1:
        print("🚀 性能评级: 优秀 (< 0.1秒)")
    elif profile_time < 0.5:
        print("✅ 性能评级: 良好 (< 0.5秒)")
    elif profile_time < 1.0:
        print("⚠️  性能评级: 一般 (< 1.0秒)")
    else:
        print("🐌 性能评级: 需要优化 (> 1.0秒)")
    
    return True

def test_dify_connection():
    """测试Dify连接（需要管理员登录）"""
    print("\n🔗 测试Dify连接...")
    print("注意: 这需要在管理员后台的Dify测试页面进行")
    print("访问: http://localhost:8000/admin/dify-test")
    print("使用用户ID: user_001")
    print("测试查询: 你好，请介绍一下自己")

if __name__ == "__main__":
    try:
        success = test_api_performance()
        test_dify_connection()
        
        if success:
            print("\n🎉 所有测试通过！系统运行正常。")
        else:
            print("\n❌ 部分测试失败，请检查系统状态。")
            sys.exit(1)
            
    except Exception as e:
        print(f"\n💥 测试过程中发生错误: {e}")
        sys.exit(1)