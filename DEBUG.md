# Cursor/VS Code 调试指南

## 快速开始

### 1. 安装必要的扩展

Cursor 会自动推荐安装扩展，或手动安装：
- **Python** (ms-python.python)
- **Debugpy** (ms-python.debugpy)
- **Black Formatter** (ms-python.black-formatter)
- **Flake8** (ms-python.flake8)

### 2. 配置 Python 解释器

1. 按 `Cmd+Shift+P` (macOS) 或 `Ctrl+Shift+P` (Windows/Linux)
2. 输入 "Python: Select Interpreter"
3. 选择 `.venv/bin/python`（项目虚拟环境）

### 3. 开始调试

#### 方式 1：使用调试面板

1. 打开调试面板：点击左侧调试图标，或按 `Cmd+Shift+D` (macOS) / `Ctrl+Shift+D` (Windows/Linux)
2. 选择调试配置（顶部下拉菜单）：
   - **Python: FastAPI (开发模式)** - 调试 FastAPI 应用
   - **Python: 当前文件** - 调试当前打开的文件
   - **Python: example.py** - 调试示例脚本
   - **Python: 测试** - 调试测试用例
3. 点击绿色播放按钮或按 `F5` 开始调试

#### 方式 2：使用断点

1. 在代码左侧点击设置断点（红色圆点）
2. 按 `F5` 启动调试
3. 程序会在断点处暂停，可以：
   - 查看变量值（悬停或查看"变量"面板）
   - 单步执行（F10 单步跳过，F11 单步进入）
   - 查看调用堆栈
   - 在"调试控制台"中执行表达式

## 调试配置说明

### Python: FastAPI (开发模式)

启动 FastAPI 开发服务器，支持：
- 自动重载（`--reload`）
- 断点调试
- 热重载代码修改

**使用场景：**
- 调试 API 端点
- 调试路由处理逻辑
- 调试 Agent 执行流程

**使用方法：**
1. 在 `src/api/routes.py` 或其他文件中设置断点
2. 选择 "Python: FastAPI (开发模式)"
3. 按 `F5` 启动
4. 在浏览器中访问 `http://localhost:8000/api/v1/tasks` 触发断点

### Python: 当前文件

调试当前打开的 Python 文件。

**使用场景：**
- 测试单个模块
- 调试工具脚本

**使用方法：**
1. 打开要调试的文件（如 `example.py`）
2. 设置断点
3. 选择 "Python: 当前文件"
4. 按 `F5` 启动

### Python: example.py

专门用于调试示例脚本。

**使用场景：**
- 测试 Agent 基本功能
- 调试任务执行流程

### Python: 测试

运行和调试测试用例。

**使用场景：**
- 调试失败的测试
- 单步执行测试逻辑

**使用方法：**
1. 在测试文件中设置断点（如 `tests/test_api.py`）
2. 选择 "Python: 测试"
3. 按 `F5` 启动
4. 测试会在断点处暂停

### Python: 附加到进程

附加到已运行的进程进行调试。

**使用场景：**
- 调试正在运行的服务
- 调试远程进程

**使用方法：**
1. 在代码中添加：
   ```python
   import debugpy
   debugpy.listen(5678)
   debugpy.wait_for_client()  # 可选：等待调试器连接
   ```
2. 启动你的程序
3. 选择 "Python: 附加到进程"
4. 按 `F5` 附加

## 常用调试快捷键

| 快捷键 | 功能 |
|--------|------|
| `F5` | 启动/继续调试 |
| `F9` | 切换断点 |
| `F10` | 单步跳过（Step Over） |
| `F11` | 单步进入（Step Into） |
| `Shift+F11` | 单步跳出（Step Out） |
| `Ctrl+Shift+F5` | 重新启动调试 |
| `Shift+F5` | 停止调试 |

## 调试技巧

### 1. 条件断点

右键点击断点，选择"编辑断点"，可以设置条件：
- 仅在满足某个条件时暂停
- 仅在变量值改变时暂停
- 设置命中次数

**示例：**
```python
# 仅在 iteration_count > 5 时暂停
if iteration_count > 5:
    breakpoint()  # 或设置条件断点
```

### 2. 日志点（Logpoints）

右键点击断点，选择"添加日志点"：
- 不暂停程序执行
- 输出日志信息
- 可以包含表达式

**示例：**
```
任务 ID: {task_id}, 状态: {status}
```

### 3. 调试控制台

在调试时，可以使用调试控制台：
- 执行 Python 表达式
- 查看变量值
- 调用函数
- 修改变量（临时测试）

### 4. 监视表达式

在"监视"面板中添加表达式，实时查看值：
- 复杂表达式
- 函数调用结果
- 对象属性

### 5. 调用堆栈

查看函数调用链：
- 了解代码执行路径
- 查看每个调用帧的变量
- 跳转到任意调用帧

## 调试常见场景

### 场景 1：调试 API 请求处理

```python
# 在 src/api/routes.py 中设置断点
@router.post("/tasks", response_model=TaskResponse)
async def create_task(request: TaskCreateRequest):
    # 在这里设置断点
    agent = ReactAgent()  # ← 断点
    # ...
```

1. 设置断点
2. 启动 "Python: FastAPI (开发模式)"
3. 发送 POST 请求到 `/api/v1/tasks`
4. 程序在断点处暂停

### 场景 2：调试 ReAct 循环

```python
# 在 src/agent/nodes.py 中设置断点
async def observe(self, state: AgentState) -> AgentState:
    # 在这里设置断点
    logger.info(f"执行观察节点 - 任务: {state['task_id']}")  # ← 断点
    # ...
```

1. 设置断点
2. 启动 FastAPI 调试配置
3. 创建任务
4. 观察 ReAct 循环的每个步骤

### 场景 3：调试 Gemini API 调用

```python
# 在 src/llm/gemini_client.py 中设置断点
async def generate(self, prompt: str, ...):
    # 在这里设置断点
    response = await self._async_generate(prompt, generation_config)  # ← 断点
    return response.text
```

### 场景 4：调试 Playwright 操作

```python
# 在 src/playwright_wrapper/operations.py 中设置断点
async def click(self, selector: str, ...):
    # 在这里设置断点
    await self.wait_strategy.wait_for_selector(...)  # ← 断点
    # ...
```

## 环境变量调试

调试配置会自动读取 `.env` 文件。如果需要设置特定环境变量：

1. 编辑 `.vscode/launch.json`
2. 在 `env` 字段中添加：
```json
"env": {
    "GEMINI_API_KEY": "your_api_key_here",
    "LOG_LEVEL": "DEBUG"
}
```

## 调试技巧总结

1. **使用条件断点**：避免在循环中频繁暂停
2. **使用日志点**：查看执行流程而不暂停
3. **使用监视表达式**：实时查看关键变量
4. **使用调试控制台**：测试代码片段
5. **查看调用堆栈**：理解执行路径

## 常见问题

### Q: 断点不生效？

**解决方案：**
- 确保使用的是虚拟环境中的 Python
- 检查 Python 解释器路径是否正确
- 确保代码文件已保存
- 如果使用 `--reload`，可能需要重启调试器

### Q: 找不到模块？

**解决方案：**
- 检查 `PYTHONPATH` 设置
- 确保虚拟环境已激活
- 检查 `.vscode/settings.json` 中的 `python.defaultInterpreterPath`

### Q: 调试时看不到变量值？

**解决方案：**
- 确保 `"justMyCode": false` 在配置中
- 检查变量作用域
- 使用调试控制台手动查看

## 更多资源

- [VS Code Python 调试文档](https://code.visualstudio.com/docs/python/debugging)
- [Debugpy 文档](https://github.com/microsoft/debugpy)
