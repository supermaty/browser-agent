"""可访问性树解析模块"""

from typing import Dict, Any, List, Optional
from playwright.async_api import Page
from ..utils.logger import setup_logger

logger = setup_logger(__name__)


class AccessibilityTreeParser:
    """可访问性树解析器"""
    
    async def get_snapshot(self, page: Page) -> Dict[str, Any]:
        """
        获取页面可访问性快照
        
        Args:
            page: 页面对象
        
        Returns:
            可访问性树快照
        """
        try:
            snapshot = await page.accessibility.snapshot()
            return snapshot or {}
        except Exception as e:
            logger.error(f"获取可访问性快照失败: {e}")
            return {}
    
    def extract_interactive_elements(
        self,
        snapshot: Dict[str, Any],
        elements: Optional[List[Dict[str, Any]]] = None,
    ) -> List[Dict[str, Any]]:
        """
        提取可交互元素（按钮、链接、输入框等）
        
        Args:
            snapshot: 可访问性树快照
            elements: 当前元素列表（递归使用）
        
        Returns:
            可交互元素列表
        """
        if elements is None:
            elements = []
        
        if not snapshot:
            return elements
        
        # 检查当前元素是否可交互
        role = snapshot.get("role", "")
        interactive_roles = {
            "button", "link", "textbox", "checkbox", "radio",
            "combobox", "menuitem", "tab", "slider", "switch"
        }
        
        if role in interactive_roles or snapshot.get("value") is not None:
            element_info = {
                "role": role,
                "name": snapshot.get("name", ""),
                "value": snapshot.get("value"),
                "description": snapshot.get("description", ""),
                "keyshortcuts": snapshot.get("keyshortcuts"),
            }
            elements.append(element_info)
        
        # 递归处理子元素
        children = snapshot.get("children", [])
        for child in children:
            self.extract_interactive_elements(child, elements)
        
        return elements
    
    def find_element_by_text(
        self,
        snapshot: Dict[str, Any],
        text: str,
        exact_match: bool = False,
    ) -> Optional[Dict[str, Any]]:
        """
        根据文本查找元素
        
        Args:
            snapshot: 可访问性树快照
            text: 要查找的文本
            exact_match: 是否精确匹配
        
        Returns:
            匹配的元素，如果未找到则返回 None
        """
        if not snapshot:
            return None
        
        name = snapshot.get("name", "")
        if exact_match:
            if name == text:
                return snapshot
        else:
            if text.lower() in name.lower():
                return snapshot
        
        # 递归查找子元素
        children = snapshot.get("children", [])
        for child in children:
            result = self.find_element_by_text(child, text, exact_match)
            if result:
                return result
        
        return None
    
    def get_element_selector(
        self,
        snapshot: Dict[str, Any],
        target_element: Dict[str, Any],
    ) -> Optional[str]:
        """
        根据可访问性信息生成 CSS 选择器（简化版）
        
        Args:
            snapshot: 可访问性树快照
            target_element: 目标元素
        
        Returns:
            CSS 选择器（如果可能）
        """
        # 这是一个简化的实现
        # 实际应用中可能需要结合页面 DOM 结构
        role = target_element.get("role", "")
        name = target_element.get("name", "")
        
        if not name:
            return None
        
        # 根据角色生成选择器
        selector_map = {
            "button": f'button[aria-label*="{name}"]',
            "link": f'a[aria-label*="{name}"], a:has-text("{name}")',
            "textbox": f'input[type="text"][aria-label*="{name}"], textarea[aria-label*="{name}"]',
        }
        
        base_selector = selector_map.get(role, f'[aria-label*="{name}"]')
        return base_selector
    
    def flatten_tree(
        self,
        snapshot: Dict[str, Any],
        flat_list: Optional[List[Dict[str, Any]]] = None,
    ) -> List[Dict[str, Any]]:
        """
        将树形结构扁平化为列表
        
        Args:
            snapshot: 可访问性树快照
            flat_list: 扁平化列表（递归使用）
        
        Returns:
            扁平化的元素列表
        """
        if flat_list is None:
            flat_list = []
        
        if snapshot:
            flat_list.append(snapshot)
        
        children = snapshot.get("children", [])
        for child in children:
            self.flatten_tree(child, flat_list)
        
        return flat_list
    
    def get_element_path(
        self,
        snapshot: Dict[str, Any],
        target_element: Dict[str, Any],
        current_path: Optional[List[str]] = None,
    ) -> Optional[List[str]]:
        """
        获取元素在树中的路径
        
        Args:
            snapshot: 可访问性树快照
            target_element: 目标元素
            current_path: 当前路径（递归使用）
        
        Returns:
            元素路径列表，如果未找到则返回 None
        """
        if current_path is None:
            current_path = []
        
        if not snapshot:
            return None
        
        # 检查是否是目标元素
        if (snapshot.get("name") == target_element.get("name") and
            snapshot.get("role") == target_element.get("role")):
            return current_path + [snapshot.get("name", "")]
        
        # 递归查找子元素
        children = snapshot.get("children", [])
        for i, child in enumerate(children):
            path = self.get_element_path(
                child,
                target_element,
                current_path + [snapshot.get("name", "")]
            )
            if path:
                return path
        
        return None
