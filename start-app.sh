#!/bin/bash

# HydroMind水利大智 - 一键启动脚本
# 用于快速启动已配置好的应用（仅启动，不进行环境配置）

set -e

echo "🚀 HydroMind水利大智 - 一键启动"
echo "=================================="

# 检查是否在项目根目录
if [ ! -f "main.py" ]; then
    echo "❌ 错误: 未在项目根目录中"
    echo "请确保在 /smartstudio 目录下运行此脚本"
    exit 1
fi

# 检查虚拟环境是否存在
if [ ! -d "venv" ]; then
    echo "❌ 错误: 虚拟环境不存在"
    echo "请先运行 start-dev.sh 进行环境配置"
    exit 1
fi

# 激活虚拟环境
echo "🔌 激活虚拟环境..."
source venv/bin/activate

# 检查依赖是否已安装
echo "🔍 检查依赖..."
if ! python -c "import fastapi, uvicorn, mysql.connector" 2>/dev/null; then
    echo "❌ 错误: 依赖未完全安装"
    echo "请先运行 start-dev.sh 进行环境配置"
    exit 1
fi

# 检查 .env 文件
if [ ! -f ".env" ]; then
    echo "⚠️  .env 文件不存在，复制示例配置..."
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

echo "👋 应用已停止"