"""Playwright 操作封装 - 封装常用操作并集成行为模拟"""

import asyncio
from typing import Optional, Dict, Any, List
from playwright.async_api import Page, Locator, ElementHandle
from ..utils.logger import setup_logger
from ..utils.config import get_config
from ..behavior.human_sim import HumanSimulator
from ..behavior.wait_strategy import WaitStrategy

logger = setup_logger(__name__)


class PlaywrightOperations:
    """Playwright 操作封装类"""
    
    def __init__(self, page: Page):
        """
        初始化操作封装
        
        Args:
            page: Playwright Page 对象
        """
        self.page = page
        self.config = get_config()
        self.timeout = self.config.get("playwright.timeout", 30000)
        self.human_sim = HumanSimulator(self.config.get_behavior_config())
        self.wait_strategy = WaitStrategy()
    
    async def navigate(self, url: str, wait_until: str = "networkidle") -> None:
        """
        导航到指定 URL
        
        Args:
            url: 目标 URL
            wait_until: 等待条件 (load, domcontentloaded, networkidle, commit)
        """
        logger.info(f"导航到: {url}")
        await self.page.goto(url, wait_until=wait_until, timeout=self.timeout)
        await self.human_sim.random_delay()
    
    async def click(
        self,
        selector: str,
        wait_for_selector: bool = True,
        human_like: bool = True,
    ) -> None:
        """
        点击元素
        
        Args:
            selector: CSS 选择器或文本定位器
            wait_for_selector: 是否等待元素出现
            human_like: 是否使用人类化点击（移动鼠标轨迹）
        """
        if wait_for_selector:
            await self.wait_strategy.wait_for_selector(self.page, selector, self.timeout)
        
        element = self.page.locator(selector).first
        
        if human_like:
            # 人类化点击：先移动鼠标，再点击
            await self.human_sim.move_mouse_to_element(self.page, element)
            await self.human_sim.random_delay(min_delay=0.1, max_delay=0.3)
        
        await element.click(timeout=self.timeout)
        await self.human_sim.random_delay()
        logger.info(f"点击元素: {selector}")
    
    async def fill(
        self,
        selector: str,
        text: str,
        human_like: bool = True,
    ) -> None:
        """
        填充输入框
        
        Args:
            selector: CSS 选择器
            text: 要输入的文本
            human_like: 是否使用人类化输入（逐字符输入）
        """
        await self.wait_strategy.wait_for_selector(self.page, selector, self.timeout)
        element = self.page.locator(selector).first
        
        if human_like:
            await element.click(timeout=self.timeout)
            await self.human_sim.random_delay(min_delay=0.1, max_delay=0.2)
            await self.human_sim.type_text(self.page, text)
        else:
            await element.fill(text)
        
        await self.human_sim.random_delay()
        logger.info(f"填充输入框: {selector}")
    
    async def get_text(self, selector: str) -> str:
        """
        获取元素文本
        
        Args:
            selector: CSS 选择器
        
        Returns:
            元素文本内容
        """
        await self.wait_strategy.wait_for_selector(self.page, selector, self.timeout)
        element = self.page.locator(selector).first
        text = await element.text_content()
        return text or ""
    
    async def get_attribute(self, selector: str, attribute: str) -> Optional[str]:
        """
        获取元素属性
        
        Args:
            selector: CSS 选择器
            attribute: 属性名
        
        Returns:
            属性值
        """
        await self.wait_strategy.wait_for_selector(self.page, selector, self.timeout)
        element = self.page.locator(selector).first
        return await element.get_attribute(attribute)
    
    async def wait_for_load_state(self, state: str = "networkidle") -> None:
        """
        等待页面加载状态
        
        Args:
            state: 加载状态 (load, domcontentloaded, networkidle)
        """
        await self.page.wait_for_load_state(state, timeout=self.timeout)
    
    async def scroll_to_element(self, selector: str, human_like: bool = True) -> None:
        """
        滚动到元素
        
        Args:
            selector: CSS 选择器
            human_like: 是否使用人类化滚动（平滑滚动）
        """
        await self.wait_strategy.wait_for_selector(self.page, selector, self.timeout)
        element = self.page.locator(selector).first
        
        if human_like:
            await self.human_sim.scroll_to_element(self.page, element)
        else:
            await element.scroll_into_view_if_needed(timeout=self.timeout)
        
        await self.human_sim.random_delay()
    
    async def get_all_elements(self, selector: str) -> List[Locator]:
        """
        获取所有匹配的元素
        
        Args:
            selector: CSS 选择器
        
        Returns:
            元素列表
        """
        await self.wait_strategy.wait_for_selector(self.page, selector, self.timeout)
        elements = self.page.locator(selector).all()
        return elements
    
    async def evaluate(self, script: str) -> Any:
        """
        在页面上下文中执行 JavaScript
        
        Args:
            script: JavaScript 代码
        
        Returns:
            执行结果
        """
        return await self.page.evaluate(script)
    
    async def screenshot(
        self,
        path: Optional[str] = None,
        full_page: bool = True,
        format: Optional[str] = None,
    ) -> bytes:
        """
        截图
        
        Args:
            path: 保存路径（可选）
            full_page: 是否截取完整页面
            format: 图片格式 (png, jpeg)
        
        Returns:
            截图字节数据
        """
        vision_config = self.config.get_vision_config()
        screenshot_format = format or vision_config.get("screenshot_format", "png")
        
        screenshot_bytes = await self.page.screenshot(
            path=path,
            full_page=full_page,
            type=screenshot_format,
        )
        
        logger.info(f"截图完成: {path or '内存'}")
        return screenshot_bytes
    
    async def get_accessibility_tree(self) -> Dict[str, Any]:
        """
        获取可访问性树（从 DOM 提取）
        
        Returns:
            可访问性树快照
        """
        # 使用 DOM 方案获取可访问性树
        from ..vision.accessibility import AccessibilityTreeParser
        parser = AccessibilityTreeParser()
        snapshot = await parser.get_snapshot(self.page)
        return snapshot or {}
    
    async def wait_for_selector(
        self,
        selector: str,
        timeout: Optional[int] = None,
    ) -> None:
        """
        等待选择器出现
        
        Args:
            selector: CSS 选择器
            timeout: 超时时间（毫秒）
        """
        timeout = timeout or self.timeout
        await self.wait_strategy.wait_for_selector(self.page, selector, timeout)
