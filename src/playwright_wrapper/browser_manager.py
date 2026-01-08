"""浏览器管理器 - 管理浏览器实例池"""

import asyncio
from typing import Dict, Optional, Literal
from playwright.async_api import (
    async_playwright,
    Playwright,
    Browser,
    BrowserType,
    BrowserContext,
)
from ..utils.logger import setup_logger
from ..utils.config import get_config

logger = setup_logger(__name__)


class BrowserManager:
    """浏览器实例池管理器"""
    
    def __init__(self):
        """初始化浏览器管理器"""
        self.config = get_config().get_playwright_config()
        self._playwright: Optional[Playwright] = None
        self._browser: Optional[Browser] = None
        self._lock = asyncio.Lock()
        self._active_sessions: Dict[str, BrowserContext] = {}
        self._max_sessions = self.config.get("max_concurrent_sessions", 10)
    
    async def initialize(self) -> None:
        """初始化 Playwright 和浏览器"""
        if self._playwright is None:
            async with self._lock:
                if self._playwright is None:
                    logger.info("初始化 Playwright...")
                    self._playwright = await async_playwright().start()
                    
                    browser_type_name = self.config.get("browser", "chromium")
                    browser_type: BrowserType = getattr(
                        self._playwright, 
                        browser_type_name.lower()
                    )
                    
                    logger.info(f"启动浏览器: {browser_type_name} (headless={self.config.get('headless', True)})")
                    self._browser = await browser_type.launch(
                        headless=self.config.get("headless", True),
                        args=[
                            "--disable-blink-features=AutomationControlled",
                            "--disable-dev-shm-usage",
                            "--no-sandbox",
                        ]
                    )
                    logger.info("浏览器启动成功")
    
    async def close(self) -> None:
        """关闭浏览器和 Playwright"""
        async with self._lock:
            # 关闭所有会话
            for session_id, context in list(self._active_sessions.items()):
                try:
                    await context.close()
                    logger.info(f"关闭会话: {session_id}")
                except Exception as e:
                    logger.error(f"关闭会话失败 {session_id}: {e}")
            self._active_sessions.clear()
            
            # 关闭浏览器
            if self._browser:
                try:
                    await self._browser.close()
                    logger.info("浏览器已关闭")
                except Exception as e:
                    logger.error(f"关闭浏览器失败: {e}")
                finally:
                    self._browser = None
            
            # 关闭 Playwright
            if self._playwright:
                try:
                    await self._playwright.stop()
                    logger.info("Playwright 已停止")
                except Exception as e:
                    logger.error(f"停止 Playwright 失败: {e}")
                finally:
                    self._playwright = None
    
    async def create_context(
        self, 
        session_id: str,
        user_agent: Optional[str] = None,
        viewport: Optional[Dict[str, int]] = None,
    ) -> BrowserContext:
        """
        创建浏览器上下文（会话）
        
        Args:
            session_id: 会话 ID
            user_agent: 自定义 User-Agent
            viewport: 视口大小 {"width": 1920, "height": 1080}
        
        Returns:
            浏览器上下文
        """
        await self.initialize()
        
        if len(self._active_sessions) >= self._max_sessions:
            raise RuntimeError(
                f"达到最大并发会话数限制: {self._max_sessions}"
            )
        
        if session_id in self._active_sessions:
            logger.warning(f"会话已存在: {session_id}")
            return self._active_sessions[session_id]
        
        config_viewport = self.config.get("viewport", {"width": 1920, "height": 1080})
        viewport = viewport or config_viewport
        
        user_agent = user_agent or self.config.get("user_agent")
        
        context_options = {
            "viewport": viewport,
            "ignore_https_errors": True,
            "java_script_enabled": True,
        }
        
        if user_agent:
            context_options["user_agent"] = user_agent
        
        context = await self._browser.new_context(**context_options)
        self._active_sessions[session_id] = context
        
        logger.info(f"创建新会话: {session_id} (总会话数: {len(self._active_sessions)})")
        return context
    
    async def get_context(self, session_id: str) -> Optional[BrowserContext]:
        """
        获取浏览器上下文
        
        Args:
            session_id: 会话 ID
        
        Returns:
            浏览器上下文，如果不存在则返回 None
        """
        return self._active_sessions.get(session_id)
    
    async def close_context(self, session_id: str) -> None:
        """
        关闭浏览器上下文
        
        Args:
            session_id: 会话 ID
        """
        context = self._active_sessions.pop(session_id, None)
        if context:
            try:
                await context.close()
                logger.info(f"关闭会话: {session_id}")
            except Exception as e:
                logger.error(f"关闭会话失败 {session_id}: {e}")
    
    def get_active_session_count(self) -> int:
        """获取当前活跃会话数"""
        return len(self._active_sessions)
    
    @property
    def browser(self) -> Optional[Browser]:
        """获取浏览器实例"""
        return self._browser


# 全局浏览器管理器实例
_browser_manager: Optional[BrowserManager] = None


def get_browser_manager() -> BrowserManager:
    """
    获取全局浏览器管理器实例（单例模式）
    
    Returns:
        浏览器管理器实例
    """
    global _browser_manager
    if _browser_manager is None:
        _browser_manager = BrowserManager()
    return _browser_manager
