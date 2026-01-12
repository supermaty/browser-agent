"""FastAPI 应用入口"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from src.api.routes import router
from src.api.dependencies import startup_event, shutdown_event
from src.utils.logger import setup_logger
from src.utils.config import get_config

logger = setup_logger(__name__)
config = get_config()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动
    await startup_event()
    yield
    # 关闭
    await shutdown_event()


# 创建 FastAPI 应用
app = FastAPI(
    title="浏览器自动化 Agent API",
    description="基于 LangGraph + Gemini 3 + Playwright 的浏览器自动化 Agent",
    version="1.0.0",
    lifespan=lifespan,
)

# 配置 CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产环境应该限制
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(router)


@app.get("/")
async def root():
    """根路径"""
    return {
        "name": "浏览器自动化 Agent API",
        "version": "1.0.0",
        "docs": "/docs",
        "status": "running",
    }


@app.get("/health")
async def health_check():
    """健康检查"""
    return {"status": "healthy"}


if __name__ == "__main__":
    import uvicorn
    
    api_config = config.get_api_config()
    
    print("=" * 60)
    print("建议使用命令行启动（确保使用虚拟环境中的依赖）：")
    print("  uv run uvicorn main:app --reload --host 0.0.0.0 --port 8090")
    print("  或: make run")
    print("=" * 60)
    print()
    
    uvicorn.run(
        "main:app",
        host=api_config.get("host", "0.0.0.0"),
        port=api_config.get("port", 8090),
        reload=True,
    )
