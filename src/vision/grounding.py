"""视觉定位模块 - 结合截图和可访问性树进行元素定位"""

from typing import Dict, Any, List, Optional, Tuple
import base64
from ..vision.screenshot import ScreenshotService
from ..vision.accessibility import AccessibilityTreeParser
from ..llm.gemini_client import GeminiClient
from ..utils.logger import setup_logger
from ..utils.config import get_config

logger = setup_logger(__name__)


class VisualGrounding:
    """视觉引导定位器"""
    
    def __init__(self, gemini_client: GeminiClient):
        """
        初始化视觉定位器
        
        Args:
            gemini_client: Gemini 客户端实例
        """
        self.gemini_client = gemini_client
        self.screenshot_service = ScreenshotService()
        self.accessibility_parser = AccessibilityTreeParser()
    
    async def locate_element(
        self,
        page,
        description: str,
        accessibility_snapshot: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        定位元素（结合视觉和可访问性信息）
        
        Args:
            page: 页面对象
            description: 元素描述（如"登录按钮"、"搜索框"）
            accessibility_snapshot: 可访问性快照（可选）
        
        Returns:
            元素定位信息，包含选择器和坐标
        """
        try:
            # 1. 获取截图
            screenshot_bytes = await self.screenshot_service.capture(page, full_page=True)
            screenshot_base64 = self.screenshot_service.to_base64(screenshot_bytes)
            
            # 2. 获取可访问性树（如果未提供）
            if accessibility_snapshot is None:
                accessibility_snapshot = await self.accessibility_parser.get_snapshot(page)
            
            # 3. 提取可交互元素
            interactive_elements = self.accessibility_parser.extract_interactive_elements(
                accessibility_snapshot
            )
            
            # 4. 使用 Gemini Vision API 定位元素
            location_result = await self._locate_with_vision(
                screenshot_base64,
                description,
                interactive_elements,
            )
            
            if location_result:
                # 5. 结合可访问性信息验证和优化选择器
                optimized_selector = await self._optimize_selector(
                    page,
                    location_result,
                    interactive_elements,
                )
                
                return {
                    "selector": optimized_selector,
                    "description": description,
                    "confidence": location_result.get("confidence", 0.5),
                    "bbox": location_result.get("bbox"),
                    "role": location_result.get("role"),
                }
            
            return None
        except Exception as e:
            logger.error(f"视觉定位失败: {e}")
            return None
    
    async def _locate_with_vision(
        self,
        screenshot_base64: str,
        description: str,
        interactive_elements: List[Dict[str, Any]],
    ) -> Optional[Dict[str, Any]]:
        """
        使用 Gemini Vision API 进行视觉定位
        
        Args:
            screenshot_base64: 截图的 Base64 编码
            description: 元素描述
            interactive_elements: 可交互元素列表
        
        Returns:
            定位结果
        """
        prompt = f"""
        请分析这张截图，找到描述为"{description}"的界面元素。

        可用的可交互元素信息：
        {self._format_elements(interactive_elements)}

        请返回：
        1. 元素的角色（role）：如 button, link, textbox 等
        2. 元素的大致位置（bbox）：格式为 [x, y, width, height]
        3. 元素的文本内容或标签（name）
        4. 置信度（confidence）：0-1之间的数值

        请以 JSON 格式返回，例如：
        {{
            "role": "button",
            "bbox": [100, 200, 150, 40],
            "name": "登录",
            "confidence": 0.9
        }}
"""
        
        try:
            # 调用 Gemini Vision API
            response = await self.gemini_client.generate_with_vision(
                prompt=prompt,
                image_base64=screenshot_base64,
            )
            
            # 解析响应（简化版，实际需要更robust的JSON解析）
            # 这里假设 Gemini 返回 JSON 格式
            import json
            result = json.loads(response)
            return result
        except Exception as e:
            logger.error(f"视觉定位 API 调用失败: {e}")
            # 回退：尝试从可访问性树中查找
            return self._fallback_locate(description, interactive_elements)
    
    def _format_elements(self, elements: List[Dict[str, Any]]) -> str:
        """格式化元素列表为字符串"""
        if not elements:
            return "无可用元素"
        
        formatted = []
        for i, elem in enumerate(elements[:20]):  # 限制数量
            formatted.append(
                f"{i+1}. {elem.get('role', 'unknown')}: {elem.get('name', '')}"
            )
        return "\n".join(formatted)
    
    def _fallback_locate(
        self,
        description: str,
        interactive_elements: List[Dict[str, Any]],
    ) -> Optional[Dict[str, Any]]:
        """
        回退定位方法：仅使用可访问性树
        
        Args:
            description: 元素描述
            interactive_elements: 可交互元素列表
        
        Returns:
            定位结果
        """
        for elem in interactive_elements:
            name = elem.get("name", "").lower()
            if description.lower() in name:
                return {
                    "role": elem.get("role", "unknown"),
                    "name": elem.get("name", ""),
                    "confidence": 0.6,  # 较低的置信度
                }
        return None
    
    async def _optimize_selector(
        self,
        page,
        location_result: Dict[str, Any],
        interactive_elements: List[Dict[str, Any]],
    ) -> str:
        """
        优化选择器（结合视觉定位结果和可访问性信息）
        
        Args:
            page: 页面对象
            location_result: 视觉定位结果
            interactive_elements: 可交互元素列表
        
        Returns:
            优化后的 CSS 选择器
        """
        role = location_result.get("role", "")
        name = location_result.get("name", "")
        
        # 尝试多种选择器策略
        selectors = []
        
        if name:
            # 策略1: 使用文本内容
            selectors.append(f'text="{name}"')
            selectors.append(f':has-text("{name}")')
        
        if role:
            # 策略2: 使用角色
            role_selector_map = {
                "button": "button",
                "link": "a",
                "textbox": "input[type='text'], textarea",
            }
            base_tag = role_selector_map.get(role, "")
            if base_tag and name:
                selectors.append(f'{base_tag}:has-text("{name}")')
        
        # 策略3: 使用 ARIA 标签
        if name:
            selectors.append(f'[aria-label*="{name}"]')
            selectors.append(f'[aria-labelledby*="{name}"]')
        
        # 返回第一个有效选择器（实际应用中应该验证每个选择器）
        return selectors[0] if selectors else "body"
    
    async def locate_multiple_elements(
        self,
        page,
        descriptions: List[str],
    ) -> List[Dict[str, Any]]:
        """
        批量定位多个元素
        
        Args:
            page: 页面对象
            descriptions: 元素描述列表
        
        Returns:
            定位结果列表
        """
        results = []
        accessibility_snapshot = await self.accessibility_parser.get_snapshot(page)
        
        for desc in descriptions:
            result = await self.locate_element(
                page,
                desc,
                accessibility_snapshot,
            )
            if result:
                results.append(result)
        
        return results
