"""截图服务模块"""

import base64
from io import BytesIO
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any
from urllib.parse import urlparse
from PIL import Image
from playwright.async_api import Page
from ..utils.logger import setup_logger
from ..utils.config import get_config

logger = setup_logger(__name__)


class ScreenshotService:
    """截图服务"""
    
    def __init__(self, save_dir: Optional[str] = None):
        """
        初始化截图服务
        
        Args:
            save_dir: 截图保存目录，默认为 "screenshots"
        """
        self.config = get_config().get_vision_config()
        self.format = self.config.get("screenshot_format", "png")
        self.quality = self.config.get("screenshot_quality", 90)
        self.max_size = self.config.get("max_screenshot_size", 4096)
        self.save_dir = Path(save_dir or "screenshots")
    
    async def capture(
        self,
        page: Page,
        full_page: bool = True,
        format: Optional[str] = None,
        path: Optional[str] = None,
    ) -> bytes:
        """
        捕获页面截图
        
        Args:
            page: 页面对象
            full_page: 是否截取完整页面
            format: 图片格式 (png, jpeg)
            path: 保存路径（可选）
        
        Returns:
            截图字节数据
        """
        screenshot_format = format or self.format
        
        try:
            screenshot_bytes = await page.screenshot(
                path=path,
                full_page=full_page,
                type=screenshot_format,
                quality=self.quality if screenshot_format == "jpeg" else None,
            )
            
            # 如果图片太大，进行压缩
            if len(screenshot_bytes) > 0:
                screenshot_bytes = self._resize_if_needed(screenshot_bytes)
            
            logger.info(f"截图完成: {path or '内存'}, 大小: {len(screenshot_bytes)} bytes")
            return screenshot_bytes
        except Exception as e:
            logger.error(f"截图失败: {e}")
            raise
    
    async def capture_element(
        self,
        page: Page,
        selector: str,
        path: Optional[str] = None,
    ) -> bytes:
        """
        捕获元素截图
        
        Args:
            page: 页面对象
            selector: CSS 选择器
            path: 保存路径（可选）
        
        Returns:
            截图字节数据
        """
        try:
            element = page.locator(selector).first
            screenshot_bytes = await element.screenshot(
                path=path,
                type=self.format,
                quality=self.quality if self.format == "jpeg" else None,
            )
            
            logger.info(f"元素截图完成: {selector}, 大小: {len(screenshot_bytes)} bytes")
            return screenshot_bytes
        except Exception as e:
            logger.error(f"元素截图失败 {selector}: {e}")
            raise
    
    def _resize_if_needed(self, image_bytes: bytes) -> bytes:
        """
        如果图片太大，进行压缩
        
        Args:
            image_bytes: 原始图片字节数据
        
        Returns:
            压缩后的图片字节数据
        """
        try:
            image = Image.open(BytesIO(image_bytes))
            width, height = image.size
            
            # 检查是否需要缩放
            max_dimension = max(width, height)
            if max_dimension <= self.max_size:
                return image_bytes
            
            # 计算缩放比例
            scale = self.max_size / max_dimension
            new_width = int(width * scale)
            new_height = int(height * scale)
            
            # 缩放图片
            resized_image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
            
            # 转换回字节
            output = BytesIO()
            resized_image.save(output, format=self.format, quality=self.quality)
            output.seek(0)
            
            logger.info(f"图片已压缩: {width}x{height} -> {new_width}x{new_height}")
            return output.read()
        except Exception as e:
            logger.warning(f"图片压缩失败，使用原始图片: {e}")
            return image_bytes
    
    def to_base64(self, image_bytes: bytes) -> str:
        """
        将图片字节数据转换为 Base64 字符串
        
        Args:
            image_bytes: 图片字节数据
        
        Returns:
            Base64 编码的字符串
        """
        return base64.b64encode(image_bytes).decode('utf-8')
    
    def from_base64(self, base64_string: str) -> bytes:
        """
        将 Base64 字符串转换为图片字节数据
        
        Args:
            base64_string: Base64 编码的字符串
        
        Returns:
            图片字节数据
        """
        return base64.b64decode(base64_string)
    
    def save_screenshot(
        self,
        screenshot_bytes: bytes,
        task_id: str,
        iteration: int = 0,
        current_url: Optional[str] = None,
    ) -> Optional[Path]:
        """
        保存截图到本地目录（用于调试）
        
        Args:
            screenshot_bytes: 截图字节数据
            task_id: 任务 ID
            iteration: 迭代次数
            current_url: 当前页面 URL（可选，用于生成基于域名的文件名）
        
        Returns:
            保存的截图文件路径，如果保存失败则返回 None
        """
        try:
            # 确保保存目录存在
            self.save_dir.mkdir(exist_ok=True)
            
            # 按任务ID创建子文件夹
            task_dir = self.save_dir / task_id
            task_dir.mkdir(exist_ok=True)
            
            # 生成时间戳
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]  # 毫秒级时间戳
            
            # 生成文件名：时间戳 + 迭代次数
            filename = f"{timestamp}_iter{iteration}.png"
            screenshot_path = task_dir / filename
            
            # 保存截图
            screenshot_path.write_bytes(screenshot_bytes)
            logger.info(f"截图已保存到: {screenshot_path.absolute()}")
            
            return screenshot_path
        except Exception as e:
            logger.warning(f"保存截图到本地失败: {e}，继续执行")
            return None