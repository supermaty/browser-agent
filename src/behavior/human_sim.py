"""人类行为模拟模块"""

import asyncio
import random
import math
from typing import Dict, Any, Optional
from playwright.async_api import Page, Locator
from ..utils.logger import setup_logger

logger = setup_logger(__name__)


class HumanSimulator:
    """人类行为模拟器"""
    
    def __init__(self, config: Dict[str, Any]):
        """
        初始化人类行为模拟器
        
        Args:
            config: 行为配置
        """
        self.min_delay = config.get("min_delay", 0.5)
        self.max_delay = config.get("max_delay", 2.0)
        self.mouse_trajectory = config.get("mouse_trajectory", True)
        self.random_scroll = config.get("random_scroll", True)
    
    async def random_delay(
        self,
        min_delay: Optional[float] = None,
        max_delay: Optional[float] = None,
    ) -> None:
        """
        随机延迟（模拟人类反应时间）
        
        Args:
            min_delay: 最小延迟（秒）
            max_delay: 最大延迟（秒）
        """
        min_delay = min_delay or self.min_delay
        max_delay = max_delay or self.max_delay
        
        # 使用正态分布（人类反应时间更符合正态分布）
        delay = random.gauss(
            (min_delay + max_delay) / 2,
            (max_delay - min_delay) / 4
        )
        delay = max(min_delay, min(max_delay, delay))
        
        await asyncio.sleep(delay)
    
    async def move_mouse_to_element(
        self,
        page: Page,
        element: Locator,
        smooth: bool = True,
    ) -> None:
        """
        模拟鼠标移动到元素（使用曲线轨迹）
        
        Args:
            page: 页面对象
            element: 目标元素
            smooth: 是否使用平滑轨迹
        """
        if not self.mouse_trajectory:
            return
        
        try:
            box = await element.bounding_box()
            if not box:
                return
            
            target_x = box["x"] + box["width"] / 2
            target_y = box["y"] + box["height"] / 2
            
            if smooth:
                # 获取当前鼠标位置（如果不可用则使用随机起点）
                try:
                    current_x = await page.evaluate("() => window.mouseX || window.innerWidth / 2")
                    current_y = await page.evaluate("() => window.mouseY || window.innerHeight / 2")
                except:
                    current_x = random.uniform(0, 1000)
                    current_y = random.uniform(0, 800)
                
                # 生成贝塞尔曲线控制点
                steps = random.randint(10, 20)
                points = self._generate_bezier_points(
                    (current_x, current_y),
                    (target_x, target_y),
                    steps
                )
                
                # 沿着轨迹移动鼠标
                for point in points:
                    await page.mouse.move(point[0], point[1])
                    await asyncio.sleep(random.uniform(0.01, 0.03))
            else:
                # 直接移动到目标
                await page.mouse.move(target_x, target_y)
        except Exception as e:
            logger.debug(f"鼠标移动模拟失败: {e}")
    
    def _generate_bezier_points(
        self,
        start: tuple,
        end: tuple,
        steps: int,
    ) -> list:
        """
        生成贝塞尔曲线点
        
        Args:
            start: 起始点 (x, y)
            end: 结束点 (x, y)
            steps: 步数
        
        Returns:
            点列表
        """
        # 生成随机控制点（增加轨迹的自然度）
        control1_x = start[0] + random.uniform(-200, 200)
        control1_y = start[1] + random.uniform(-200, 200)
        control2_x = end[0] + random.uniform(-200, 200)
        control2_y = end[1] + random.uniform(-200, 200)
        
        points = []
        for i in range(steps + 1):
            t = i / steps
            # 三次贝塞尔曲线公式
            x = (
                (1 - t) ** 3 * start[0] +
                3 * (1 - t) ** 2 * t * control1_x +
                3 * (1 - t) * t ** 2 * control2_x +
                t ** 3 * end[0]
            )
            y = (
                (1 - t) ** 3 * start[1] +
                3 * (1 - t) ** 2 * t * control1_y +
                3 * (1 - t) * t ** 2 * control2_y +
                t ** 3 * end[1]
            )
            points.append((x, y))
        
        return points
    
    async def type_text(
        self,
        page: Page,
        text: str,
        typing_speed: Optional[float] = None,
    ) -> None:
        """
        模拟人类打字（逐字符输入，带有随机延迟）
        
        Args:
            page: 页面对象
            text: 要输入的文本
            typing_speed: 打字速度（字符/秒），默认 5-10 字符/秒
        """
        if typing_speed is None:
            typing_speed = random.uniform(5, 10)
        
        char_delay = 1.0 / typing_speed
        
        for char in text:
            await page.keyboard.type(char, delay=char_delay * 1000)  # 转换为毫秒
            
            # 随机添加额外的延迟（模拟思考时间）
            if random.random() < 0.1:  # 10% 概率
                await asyncio.sleep(random.uniform(0.1, 0.5))
    
    async def scroll_to_element(
        self,
        page: Page,
        element: Locator,
        smooth: bool = True,
    ) -> None:
        """
        平滑滚动到元素
        
        Args:
            page: 页面对象
            element: 目标元素
            smooth: 是否平滑滚动
        """
        if not self.random_scroll:
            await element.scroll_into_view_if_needed()
            return
        
        try:
            box = await element.bounding_box()
            if not box:
                return
            
            target_y = box["y"] + box["height"] / 2
            
            # 获取当前滚动位置
            current_y = await page.evaluate("() => window.scrollY")
            
            if abs(current_y - target_y) < 100:
                # 距离很近，直接滚动
                await element.scroll_into_view_if_needed()
                return
            
            # 分多步平滑滚动
            steps = random.randint(5, 15)
            distance = target_y - current_y
            
            for i in range(steps + 1):
                progress = i / steps
                # 使用缓动函数（ease-in-out）
                eased = self._ease_in_out(progress)
                scroll_y = current_y + distance * eased
                
                await page.evaluate(f"window.scrollTo(0, {scroll_y})")
                await asyncio.sleep(random.uniform(0.05, 0.15))
            
            await element.scroll_into_view_if_needed()
        except Exception as e:
            logger.debug(f"滚动模拟失败: {e}")
            await element.scroll_into_view_if_needed()
    
    @staticmethod
    def _ease_in_out(t: float) -> float:
        """
        缓动函数（ease-in-out）
        
        Args:
            t: 进度值 [0, 1]
        
        Returns:
            缓动后的值
        """
        return t * t * (3.0 - 2.0 * t) if t < 1 else 1.0
    
    async def random_scroll_page(
        self,
        page: Page,
        min_scroll: int = 100,
        max_scroll: int = 500,
    ) -> None:
        """
        随机滚动页面（模拟阅读行为）
        
        Args:
            page: 页面对象
            min_scroll: 最小滚动距离（像素）
            max_scroll: 最大滚动距离（像素）
        """
        if not self.random_scroll:
            return
        
        scroll_distance = random.randint(min_scroll, max_scroll)
        direction = random.choice([-1, 1])  # 向上或向下
        
        await page.evaluate(
            f"window.scrollBy(0, {scroll_distance * direction})"
        )
        await self.random_delay(0.5, 1.5)
