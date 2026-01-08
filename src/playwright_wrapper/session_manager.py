"""会话管理器 - 管理每个任务的浏览器会话"""

import uuid
from typing import Optional, Dict, Any
from playwright.async_api import BrowserContext, Page
from .browser_manager import get_browser_manager
from ..utils.logger import setup_logger

logger = setup_logger(__name__)


class SessionManager:
    """会话管理器"""
    
    def __init__(self, session_id: Optional[str] = None):
        """
        初始化会话管理器
        
        Args:
            session_id: 会话 ID，如果不提供则自动生成
        """
        self.session_id = session_id or str(uuid.uuid4())
        self.browser_manager = get_browser_manager()
        self._context: Optional[BrowserContext] = None
        self._page: Optional[Page] = None
    
    async def initialize(
        self,
        user_agent: Optional[str] = None,
        viewport: Optional[Dict[str, int]] = None,
    ) -> BrowserContext:
        """
        初始化浏览器上下文
        
        Args:
            user_agent: 自定义 User-Agent
            viewport: 视口大小
        
        Returns:
            浏览器上下文
        """
        if self._context is None:
            self._context = await self.browser_manager.create_context(
                self.session_id,
                user_agent=user_agent,
                viewport=viewport,
            )
            logger.info(f"会话初始化成功: {self.session_id}")
        return self._context
    
    async def get_page(self, create_new: bool = False) -> Page:
        """
        获取或创建页面
        
        Args:
            create_new: 是否创建新页面
        
        Returns:
            页面对象
        """
        if self._context is None:
            await self.initialize()
        
        if create_new or self._page is None:
            if self._page and not self._page.is_closed():
                await self._page.close()
            
            self._page = await self._context.new_page()
            logger.info(f"创建新页面: {self.session_id}")
        
        return self._page
    
    async def close(self) -> None:
        """关闭会话"""
        try:
            if self._page and not self._page.is_closed():
                await self._page.close()
                self._page = None
            
            if self._context:
                await self.browser_manager.close_context(self.session_id)
                self._context = None
            
            logger.info(f"会话已关闭: {self.session_id}")
        except Exception as e:
            logger.error(f"关闭会话失败 {self.session_id}: {e}")
    
    @property
    def context(self) -> Optional[BrowserContext]:
        """获取浏览器上下文"""
        return self._context
    
    @property
    def page(self) -> Optional[Page]:
        """获取当前页面"""
        return self._page
    
    async def __aenter__(self):
        """异步上下文管理器入口"""
        await self.initialize()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """异步上下文管理器退出"""
        await self.close()
