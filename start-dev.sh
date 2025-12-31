#!/bin/bash

# HydroMind水利大智 - 本地开发一键启动脚本
# 用于快速启动本地开发环境

set -e

echo "🚀 HydroMind水利大智 - 本地开发环境启动"
echo "=================================="

# 检查是否在项目根目录
if [ ! -f "main.py" ]; then
    echo "❌ 错误: 未在项目根目录中"
    echo "请确保在 /smartstudio 目录下运行此脚本"
    exit 1
fi

# 检查Python环境
if ! command -v python3 &> /dev/null; then
    echo "❌ Python3 未安装"
    exit 1
fi

# 检查虚拟环境
if [ ! -d "venv" ]; then
    echo "⚠️  虚拟环境不存在，正在创建..."
    python3 -m venv venv
    echo "✅ 虚拟环境创建完成"
fi

# 激活虚拟环境
echo "🔌 激活虚拟环境..."
source venv/bin/activate

# 检查并安装依赖
if [ -f "requirements.txt" ]; then
    echo "📦 检查并安装依赖包..."
    # 安装核心依赖，避免编译问题
    pip install --upgrade pip
    pip install fastapi uvicorn mysql-connector-python python-multipart PyJWT itsdangerous requests python-dotenv jinja2 aiofiles "passlib[bcrypt]" python-json-logger pytest pytest-asyncio httpx
    echo "✅ 依赖安装完成"
else
    echo "❌ requirements.txt 文件不存在"
    exit 1
fi

# 检查 .env 文件
if [ ! -f ".env" ]; then
    echo "⚠️  .env 文件不存在，创建示例配置..."
    cp .env.example .env
    echo "📝 请编辑 .env 文件配置您的数据库连接信息"
fi

# 修复演示用户密码
echo "🔧 修复演示用户密码..."
python fix_demo_passwords.py

# 启动应用
echo "🎮 启动 HydroMind 水利大智应用..."
echo "📖 访问: http://localhost:8000"
echo "📖 API文档: http://localhost:8000/docs"
echo "🔄 开发模式 - 文件更改将自动重启"

# 启动FastAPI应用
uvicorn main:app --host 0.0.0.0 --port 8000 --reload

echo "👋 开发服务器已停止"