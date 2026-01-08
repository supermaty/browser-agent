"""截图服务模块"""

import base64
from io import BytesIO
from typing import Optional
from PIL import Image
from playwright.async_api import Page
from ..utils.logger import setup_logger
from ..utils.config import get_config

logger = setup_logger(__name__)


class ScreenshotService:
    """截图服务"""
    
    def __init__(self):
        """初始化截图服务"""
        self.config = get_config().get_vision_config()
        self.format = self.config.get("screenshot_format", "png")
        self.quality = self.config.get("screenshot_quality", 90)
        self.max_size = self.config.get("max_screenshot_size", 4096)
    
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
