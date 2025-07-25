# 智能体个性化学习系统 - 一体化演示镜像 Docker 配置

# Stage 1: Build environment to compile wheels
FROM python:3.11-slim-bullseye AS builder

# 设置工作目录
WORKDIR /app

# 安装构建依赖，用于编译bcrypt等C语言扩展
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && apt-get clean && \
    rm -rf /var/lib/apt/lists/*

# 安装构建依赖并创建wheels，以加速最终镜像的构建
COPY requirements.txt .
RUN pip wheel --no-cache-dir --wheel-dir /app/wheels -r requirements.txt

# Stage 2: Final production image
FROM python:3.11-slim-bullseye

# 设置环境变量，防止安装过程中出现交互式提示
ENV DEBIAN_FRONTEND=noninteractive

# 安装运行时依赖
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        mariadb-server \
        curl \
    && apt-get clean && \
    rm -rf /var/lib/apt/lists/*

# 设置工作目录
WORKDIR /app

# 从构建阶段复制Python wheels并安装
COPY --from=builder /app/wheels /wheels
RUN pip install --no-cache-dir --no-index --find-links=/wheels /wheels/*

# 复制整个应用代码到容器中
COPY . .

# 使入口脚本可执行
RUN chmod +x /app/entrypoint.sh

# 暴露应用运行的端口
EXPOSE 8000

# 健康检查
HEALTHCHECK --interval=30s --timeout=30s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# 设置入口脚本，在容器启动时运行
ENTRYPOINT ["/app/entrypoint.sh"]

# 默认启动命令，传递给入口脚本
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
