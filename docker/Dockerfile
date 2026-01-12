FROM python:3.10-slim

# 安装系统依赖
RUN apt-get update && apt-get install -y \
    wget \
    gnupg \
    curl \
    && rm -rf /var/lib/apt/lists/*

# 安装 uv
RUN pip install uv

# 设置工作目录
WORKDIR /app

# 复制项目文件
COPY pyproject.toml uv.lock* ./
COPY requirements.txt* ./

# 使用 uv 安装依赖
RUN uv sync --frozen || uv sync

# 安装 Playwright 浏览器
RUN uv run playwright install chromium
RUN uv run playwright install-deps chromium

# 复制应用代码
COPY . .

# 创建必要的目录
RUN mkdir -p state/checkpoints logs

# 暴露端口
EXPOSE 8090

# 启动命令
CMD ["uv", "run", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8090"]
