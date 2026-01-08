# 浏览器自动化 Agent 宿主

基于 LangGraph + Gemini 3 + Playwright 的浏览器自动化 Agent，支持 Multimodal ReAct 策略，通过 FastAPI 提供 HTTP API 服务。

## 功能特性

- **Multimodal ReAct 策略**: 观察 -> 思考 -> 行动 -> 验证的闭环
- **视觉引导定位**: 结合截图和可访问性树的混合定位
- **智能等待机制**: 动态等待元素加载
- **人类化行为模拟**: 随机延迟、鼠标轨迹模拟
- **状态持久化**: 支持任务状态恢复和断点续传
- **FastAPI HTTP API**: RESTful API 接口

## 技术栈

- Python 3.10+
- FastAPI
- LangGraph 1.0+
- Google Gemini 3
- Playwright Python SDK

## 安装

### 使用 uv（推荐）

`uv` 是一个快速的 Python 包管理器，可以显著加快依赖安装速度。

```bash
# 1. 安装 uv（如果还没有）
# macOS/Linux:
curl -LsSf https://astral.sh/uv/install.sh | sh

# 或使用 pip:
pip install uv

# 2. 使用 uv 安装依赖（会自动创建虚拟环境）
uv sync

# 3. 安装 Playwright 浏览器
uv run playwright install chromium

# 4. 安装系统依赖 (Linux)
uv run playwright install-deps chromium
```

**uv 常用命令：**
- `uv sync` - 安装所有依赖（包括开发依赖）
- `uv sync --no-dev` - 只安装生产依赖
- `uv run <command>` - 在虚拟环境中运行命令
- `uv add <package>` - 添加新依赖
- `uv remove <package>` - 移除依赖

### 使用 pip（备用）

```bash
# 安装 Python 依赖
pip install -r requirements.txt

# 安装 Playwright 浏览器
playwright install

# 安装系统依赖 (Linux)
playwright install-deps
```

## 配置

复制并编辑配置文件：

```bash
cp config/config.yaml.example config/config.yaml
```

设置环境变量（推荐使用 .env 文件）：

**方式 1：使用 .env 文件（推荐）**

```bash
# 复制示例文件
cp .env.example .env

# 编辑 .env 文件，设置你的 API Key
# GEMINI_API_KEY=your_api_key_here
```

**方式 2：使用环境变量**

```bash
export GEMINI_API_KEY=your_api_key_here
```

## 运行

### 开发模式

使用 uv：
```bash
uv run uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

或直接运行：
```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### 生产模式

```bash
gunicorn -w 4 -k uvicorn.workers.UvicornWorker main:app --bind 0.0.0.0:8000
```

## API 文档

启动服务后，访问：
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Docker 部署

```bash
docker-compose up -d
```

## 使用示例

```python
import requests

# 创建任务
response = requests.post("http://localhost:8000/api/v1/tasks", json={
    "task": "打开小书，使用我的账号密码登陆，搜索'iphone'，找到前10条笔记中最有意思的一条笔记，添加评论'真有意思'",
    "credentials": {
        "username": "your_username",
        "password": "your_password"
    }
})

task_id = response.json()["task_id"]

# 查询任务状态
status = requests.get(f"http://localhost:8000/api/v1/tasks/{task_id}")
print(status.json())
```
