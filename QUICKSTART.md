# 快速开始指南

## 使用 uv 安装和运行

### 1. 安装 uv（如果尚未安装）

**macOS/Linux:**
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

**或使用 pip:**
```bash
pip install uv
```

**Windows (PowerShell):**
```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

### 2. 安装项目依赖

```bash
# 安装所有依赖（包括开发依赖）
uv sync

# 或只安装生产依赖
uv sync --no-dev
```

这会自动：
- 创建虚拟环境（`.venv/`）
- 安装所有依赖包
- 生成 `uv.lock` 文件（建议提交到版本控制）

### 3. 安装 Playwright 浏览器

```bash
# 安装 Chromium 浏览器
uv run playwright install chromium

# 安装系统依赖（Linux）
uv run playwright install-deps chromium
```

### 4. 配置环境变量

**推荐使用 .env 文件：**

```bash
# 复制示例文件
cp .env.example .env

# 编辑 .env 文件，设置你的 API Key
# 使用你喜欢的编辑器打开 .env，将 GEMINI_API_KEY 设置为实际值
```

`.env` 文件内容示例：
```bash
GEMINI_API_KEY=your_actual_api_key_here
```

**或者使用环境变量：**

```bash
export GEMINI_API_KEY=your_api_key_here
```

**注意：** `.env` 文件已被添加到 `.gitignore`，不会被提交到版本控制，确保 API Key 安全。

### 5. 配置项目

```bash
# 复制配置文件
cp config/config.yaml.example config/config.yaml

# 根据需要编辑 config/config.yaml
```

### 6. 运行应用

**开发模式（推荐使用命令行）：**

方式 1：使用 uv（推荐）
```bash
uv run uvicorn main:app --reload --host 0.0.0.0 --port 8090
```

方式 2：使用 Make
```bash
make run
```

方式 3：在激活的虚拟环境中运行
```bash
source .venv/bin/activate  # Linux/macOS
uvicorn main:app --reload --host 0.0.0.0 --port 8090
```

**或运行示例脚本：**
```bash
uv run python example.py
```

**⚠️ 重要提示：**
- ✅ **正确**：`uv run uvicorn main:app` 或 `make run`（自动使用虚拟环境）
- ❌ **错误**：直接运行 `python main.py`（可能找不到依赖）

### 7. 运行测试

```bash
uv run pytest
```

## uv 常用命令

```bash
# 安装依赖
uv sync

# 添加新依赖
uv add package-name

# 添加开发依赖
uv add --dev package-name

# 移除依赖
uv remove package-name

# 更新依赖
uv sync --upgrade

# 在虚拟环境中运行命令
uv run <command>

# 激活虚拟环境（如果需要在其中工作）
source .venv/bin/activate  # Linux/macOS
.venv\Scripts\activate     # Windows
```

## 迁移说明

项目已从 `requirements.txt` 迁移到 `pyproject.toml`：

- ✅ `pyproject.toml` - 主要的依赖配置文件（Python 标准）
- ✅ `requirements.txt` - 保留用于兼容性（如果需要）
- ✅ `requirements-dev.txt` - 已合并到 `pyproject.toml` 的 `[project.optional-dependencies]`

**推荐使用 `uv sync` 安装依赖**，这样会：
- 更快（uv 比 pip 快很多）
- 自动管理虚拟环境
- 生成锁定文件确保依赖版本一致性

## 故障排除

### 问题：uv 命令未找到

**解决方案：**
1. 确保已正确安装 uv（见步骤 1）
2. 将 uv 添加到 PATH：
   ```bash
   export PATH="$HOME/.local/bin:$PATH"  # Linux/macOS
   ```
3. 重启终端

### 问题：Playwright 浏览器安装失败

**解决方案：**
```bash
# 确保安装了系统依赖
uv run playwright install-deps chromium

# 或手动安装
sudo apt-get install -y libnss3 libnspr4 libatk1.0-0 libatk-bridge2.0-0 \
  libcups2 libdrm2 libxkbcommon0 libxcomposite1 libxdamage1 libxfixes3 \
  libxrandr2 libgbm1 libasound2
```

### 问题：GEMINI_API_KEY 未设置

**解决方案：**
```bash
# 检查环境变量
echo $GEMINI_API_KEY

# 设置环境变量
export GEMINI_API_KEY=your_api_key_here

# 或编辑 config/config.yaml，直接设置 api_key
```
