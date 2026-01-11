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

### 开发模式（推荐使用命令行）

**方式 1：使用 uv（推荐）**
```bash
uv run uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

**方式 2：使用 Make**
```bash
make run
```

**方式 3：在激活的虚拟环境中运行**
```bash
# 激活虚拟环境
source .venv/bin/activate  # Linux/macOS
# 或 .venv\Scripts\activate  # Windows

# 运行
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

**注意：** 不要直接运行 `python main.py`，这会跳过虚拟环境中的依赖。应使用 `uv run` 或先激活虚拟环境。

### 生产模式

```bash
gunicorn -w 4 -k uvicorn.workers.UvicornWorker main:app --bind 0.0.0.0:8000
```

## API 文档

启动服务后，访问：
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## 调试

### 使用 Cursor/VS Code 调试

1. **打开调试面板**：点击左侧调试图标或按 `Cmd+Shift+D` (macOS) / `Ctrl+Shift+D` (Windows/Linux)

2. **选择调试配置**（顶部下拉菜单）：
   - **Python: FastAPI (开发模式)** - 调试 FastAPI 应用
   - **Python: 当前文件** - 调试当前打开的文件
   - **Python: example.py** - 调试示例脚本
   - **Python: 测试** - 调试测试用例

3. **设置断点**：在代码左侧点击设置断点（红色圆点）

4. **启动调试**：按 `F5` 或点击绿色播放按钮

5. **常用调试快捷键**：
   - `F5` - 启动/继续调试
   - `F9` - 切换断点
   - `F10` - 单步跳过（Step Over）
   - `F11` - 单步进入（Step Into）
   - `Shift+F11` - 单步跳出（Step Out）
   - `Shift+F5` - 停止调试

详细调试指南请查看 [DEBUG.md](DEBUG.md)

## Docker 部署

```bash
docker-compose up -d
```

## 使用示例

### 示例 1: 自然语言任务（自动提取网址）

Agent 会自动从任务描述中提取或推断目标网址：

```python
import requests

# 创建任务（Agent 会自动从"打开小书"推断出 https://www.xiaohongshu.com）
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

### 示例 2: 直接提供网址

```python
# 如果任务中直接包含 URL，Agent 会自动提取
response = requests.post("http://localhost:8000/api/v1/tasks", json={
    "task": "打开 https://www.baidu.com，搜索'Python 教程'"
})
```

### 示例 3: 语义推断网址

Agent 会根据任务意图推断目标网站：

```python
# Agent 会从"打开百度"推断出 https://www.baidu.com
response = requests.post("http://localhost:8000/api/v1/tasks", json={
    "task": "打开百度，搜索'LangGraph'"
})
```

### URL 提取机制

Agent 使用三种方式提取或推断网址：

1. **直接提取**: 从任务中提取直接的 URL（如 `https://www.example.com`）
2. **网站映射**: 从预定义的网站映射表中查找（如 "小书" → `https://www.xiaohongshu.com`）
3. **LLM 推断**: 使用 Gemini 根据任务语义推断目标网址

支持的常用网站映射包括：百度、Google、小红书、知乎、GitHub 等。
