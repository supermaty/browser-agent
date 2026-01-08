"""智能等待策略模块"""

import asyncio
from typing import Optional
from playwright.async_api import Page, TimeoutError as PlaywrightTimeoutError
from ..utils.logger import setup_logger

logger = setup_logger(__name__)


class WaitStrategy:
    """智能等待策略"""
    
    async def wait_for_selector(
        self,
        page: Page,
        selector: str,
        timeout: int = 30000,
        state: str = "visible",
    ) -> None:
        """
        等待选择器出现（带重试机制）
        
        Args:
            page: 页面对象
            selector: CSS 选择器
            timeout: 超时时间（毫秒）
            state: 等待状态 (attached, detached, visible, hidden)
        """
        try:
            await page.wait_for_selector(
                selector,
                state=state,
                timeout=timeout
            )
        except PlaywrightTimeoutError as e:
            logger.warning(f"等待选择器超时: {selector}")
            raise
    
    async def wait_for_load_state(
        self,
        page: Page,
        state: str = "networkidle",
        timeout: int = 30000,
    ) -> None:
        """
        等待页面加载状态
        
        Args:
            page: 页面对象
            state: 加载状态 (load, domcontentloaded, networkidle)
            timeout: 超时时间（毫秒）
        """
        try:
            await page.wait_for_load_state(state, timeout=timeout)
        except PlaywrightTimeoutError as e:
            logger.warning(f"等待页面加载状态超时: {state}")
            raise
    
    async def wait_for_navigation(
        self,
        page: Page,
        timeout: int = 30000,
        wait_until: str = "networkidle",
    ) -> None:
        """
        等待页面导航完成
        
        Args:
            page: 页面对象
            timeout: 超时时间（毫秒）
            wait_until: 等待条件
        """
        try:
            await page.wait_for_load_state(wait_until, timeout=timeout)
        except PlaywrightTimeoutError as e:
            logger.warning(f"等待导航超时: {wait_until}")
            raise
    
    async def wait_for_element_clickable(
        self,
        page: Page,
        selector: str,
        timeout: int = 30000,
    ) -> None:
        """
        等待元素可点击
        
        Args:
            page: 页面对象
            selector: CSS 选择器
            timeout: 超时时间（毫秒）
        """
        # 等待元素可见且启用
        await self.wait_for_selector(page, selector, timeout, state="visible")
        
        # 检查元素是否可点击
        try:
            await page.wait_for_function(
                f"""
                () => {{
                    const el = document.querySelector('{selector}');
                    return el && el.offsetParent !== null && !el.disabled;
                }}
                """,
                timeout=timeout
            )
        except PlaywrightTimeoutError:
            logger.warning(f"元素不可点击: {selector}")
            raise
    
    async def wait_for_text(
        self,
        page: Page,
        text: str,
        timeout: int = 30000,
    ) -> None:
        """
        等待页面中出现指定文本
        
        Args:
            page: 页面对象
            text: 要等待的文本
            timeout: 超时时间（毫秒）
        """
        try:
            await page.wait_for_function(
                f"document.body.innerText.includes('{text}')",
                timeout=timeout
            )
        except PlaywrightTimeoutError:
            logger.warning(f"等待文本超时: {text}")
            raise
    
    async def wait_for_network_idle(
        self,
        page: Page,
        timeout: int = 30000,
        idle_time: int = 500,
    ) -> None:
        """
        等待网络空闲（无请求）
        
        Args:
            page: 页面对象
            timeout: 超时时间（毫秒）
            idle_time: 空闲时间（毫秒）
        """
        try:
            await page.wait_for_load_state("networkidle", timeout=timeout)
        except PlaywrightTimeoutError:
            # 如果 networkidle 超时，尝试等待一段时间后继续
            logger.warning(f"网络空闲等待超时，等待 {idle_time}ms 后继续")
            await asyncio.sleep(idle_time / 1000)
    
    async def wait_with_retry(
        self,
        condition_func,
        max_retries: int = 3,
        retry_delay: float = 1.0,
        timeout: int = 30000,
    ) -> bool:
        """
        带重试的等待
        
        Args:
            condition_func: 条件函数（异步）
            max_retries: 最大重试次数
            retry_delay: 重试延迟（秒）
            timeout: 单次超时时间（毫秒）
        
        Returns:
            是否成功
        """
        for attempt in range(max_retries):
            try:
                await asyncio.wait_for(condition_func(), timeout=timeout / 1000)
                return True
            except (asyncio.TimeoutError, Exception) as e:
                if attempt < max_retries - 1:
                    logger.debug(f"等待失败，重试 {attempt + 1}/{max_retries}: {e}")
                    await asyncio.sleep(retry_delay)
                else:
                    logger.error(f"等待失败，已达最大重试次数: {e}")
                    return False
        return False
