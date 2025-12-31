# HydroMind水利大智 - 本地开发指南

## 一键启动脚本

本项目提供了多个启动脚本，以满足不同场景的需求。

### start-dev.sh 脚本功能

- 检查项目环境
- 创建并激活虚拟环境
- 安装必要的依赖包
- 启动开发服务器
- 自动重启功能（监听文件更改）

### start-dev-simple.sh 脚本功能

- 检查项目环境
- 创建并激活虚拟环境
- 安装核心依赖包（避免编译问题）
- 启动开发服务器
- 自动重启功能（监听文件更改）

### start-app.sh 脚本功能（推荐日常使用）

- 检查已配置的环境
- 激活虚拟环境
- 直接启动应用（不进行环境配置）
- 自动重启功能（监听文件更改）

### 使用方法

```bash
# 给脚本添加执行权限
chmod +x start-dev.sh start-dev-simple.sh start-app.sh

# 首次运行（包含环境配置）
./start-dev.sh

# 或使用简化版（避免编译问题）
./start-dev-simple.sh

# 日常开发使用（仅启动应用）
./start-app.sh
```

### 访问应用

启动后，您可以通过以下地址访问应用：

- 主页: http://localhost:8000
- API文档: http://localhost:8000/docs
- 健康检查: http://localhost:8000/health

### 开发特性

- **自动重启**: 当代码更改时，服务器会自动重启
- **开发模式**: 启用调试模式，方便开发调试
- **热重载**: 实时查看代码更改效果

### 环境配置

脚本会自动检查并创建 `.env` 文件，如不存在会从 `.env.example` 复制一份。
请确保在运行脚本前配置好数据库连接信息。

### Docker vs 本地开发

- **Docker版**: 适用于部署和生产环境，使用 `docker-compose up` 启动
- **本地开发版**: 适用于开发调试，使用 `start-dev-simple.sh` 启动，提供热重载功能

## 项目结构

- `main.py` - 应用主入口
- `templates/` - HTML模板文件
- `static/` - 静态资源文件
- `services/` - 业务逻辑服务
- `routers/` - 路由定义
- `core/` - 核心模块