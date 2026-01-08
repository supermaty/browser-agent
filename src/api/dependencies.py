"""FastAPI 依赖注入"""

from typing import AsyncGenerator
from fastapi import HTTPException
from ..playwright_wrapper.browser_manager import get_browser_manager
from ..utils.logger import setup_logger

logger = setup_logger(__name__)


async def get_browser_manager_dependency() -> AsyncGenerator:
    """获取浏览器管理器依赖"""
    manager = get_browser_manager()
    try:
        yield manager
    finally:
        # 注意：这里不关闭管理器，因为它是全局单例
        pass


async def startup_event():
    """应用启动事件"""
    logger.info("应用启动，初始化浏览器管理器...")
    manager = get_browser_manager()
    await manager.initialize()
    logger.info("浏览器管理器初始化完成")


async def shutdown_event():
    """应用关闭事件"""
    logger.info("应用关闭，清理浏览器管理器...")
    manager = get_browser_manager()
    await manager.close()
    logger.info("浏览器管理器清理完成")
