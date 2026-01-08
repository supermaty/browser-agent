"""LangGraph 节点实现 - ReAct 循环节点"""

import json
from typing import Dict, Any, List
from ..agent.state import AgentState
from ..llm.gemini_client import GeminiClient
from ..llm.prompts import PromptTemplates
from ..vision.screenshot import ScreenshotService
from ..vision.accessibility import AccessibilityTreeParser
from ..vision.grounding import VisualGrounding
from ..playwright_wrapper.session_manager import SessionManager
from ..playwright_wrapper.operations import PlaywrightOperations
from ..utils.logger import setup_logger

logger = setup_logger(__name__)


class ReactNodes:
    """ReAct 循环节点"""
    
    def __init__(
        self,
        session_manager: SessionManager,
        gemini_client: GeminiClient,
    ):
        """
        初始化 ReAct 节点
        
        Args:
            session_manager: 会话管理器
            gemini_client: Gemini 客户端
        """
        self.session_manager = session_manager
        self.gemini_client = gemini_client
        self.screenshot_service = ScreenshotService()
        self.accessibility_parser = AccessibilityTreeParser()
        # VisualGrounding 延迟初始化，避免循环依赖
        self._visual_grounding = None
    
    async def observe(self, state: AgentState) -> AgentState:
        """
        观察节点：获取当前页面状态
        
        Args:
            state: 当前状态
        
        Returns:
            更新后的状态
        """
        logger.info(f"执行观察节点 - 任务: {state['task_id']}")
        
        try:
            page = await self.session_manager.get_page()
            
            # 1. 获取当前 URL
            current_url = page.url
            state["current_url"] = current_url
            logger.info(f"当前 URL: {current_url}")
            
            # 2. 截图
            screenshot_bytes = await self.screenshot_service.capture(page, full_page=True)
            screenshot_base64 = self.screenshot_service.to_base64(screenshot_bytes)
            state["screenshot"] = screenshot_base64
            
            # 3. 获取可访问性树
            accessibility_tree = await self.accessibility_parser.get_snapshot(page)
            state["accessibility_tree"] = accessibility_tree
            
            # 4. 提取关键信息摘要
            interactive_elements = self.accessibility_parser.extract_interactive_elements(
                accessibility_tree
            )
            
            # 5. 使用 LLM 分析页面状态
            accessibility_summary = self._format_accessibility_summary(interactive_elements)
            
            prompt = PromptTemplates.format_react_observe(
                task=state["task"],
                screenshot_desc="已获取页面截图",
                accessibility_summary=accessibility_summary,
                url=current_url,
            )
            
            # 由于是视觉分析，需要传入截图
            observation = await self.gemini_client.generate_with_vision(
                prompt=prompt,
                image_base64=screenshot_base64,
            )
            
            state["observation"] = observation
            logger.info(f"观察完成: {observation[:100]}...")
            
        except Exception as e:
            error_msg = f"观察节点执行失败: {str(e)}"
            logger.error(error_msg)
            state["error"] = error_msg
            state["is_complete"] = True  # 出错时结束
        
        return state
    
    async def think(self, state: AgentState) -> AgentState:
        """
        思考节点：分析观察结果，决定下一步行动
        
        Args:
            state: 当前状态
        
        Returns:
            更新后的状态
        """
        logger.info(f"执行思考节点 - 任务: {state['task_id']}")
        
        try:
            # 构建历史记录
            history_str = self._format_history(state["history"])
            
            prompt = PromptTemplates.format_react_think(
                task=state["task"],
                observation=state["observation"],
                history=history_str,
            )
            
            # 生成思考结果
            response = await self.gemini_client.generate(prompt)
            
            # 解析 JSON 响应
            try:
                thought_data = json.loads(response)
            except json.JSONDecodeError:
                # 如果响应不是纯 JSON，尝试提取 JSON 部分
                thought_data = self._extract_json_from_response(response)
            
            state["thought"] = thought_data.get("thought", response)
            state["action"] = thought_data.get("action", "error")
            state["action_params"] = thought_data.get("action_params", {})
            
            logger.info(f"思考完成 - 动作: {state['action']}")
            
        except Exception as e:
            error_msg = f"思考节点执行失败: {str(e)}"
            logger.error(error_msg)
            state["error"] = error_msg
            state["action"] = "error"
            state["is_complete"] = True
        
        return state
    
    async def act(self, state: AgentState) -> AgentState:
        """
        行动节点：执行动作
        
        Args:
            state: 当前状态
        
        Returns:
            更新后的状态
        """
        logger.info(f"执行行动节点 - 动作: {state['action']} - 任务: {state['task_id']}")
        
        action = state.get("action")
        action_params = state.get("action_params", {})
        
        try:
            page = await self.session_manager.get_page()
            ops = PlaywrightOperations(page)
            
            if action == "navigate":
                url = action_params.get("url", "")
                await ops.navigate(url)
                result = f"已导航到: {url}"
            
            elif action == "click":
                selector = action_params.get("selector", "")
                # 如果选择器是描述，尝试视觉定位
                if not selector.startswith(("http", "/", ".", "#", "[", "text=")):
                    visual_grounding = self._get_visual_grounding()
                    location_result = await visual_grounding.locate_element(
                        page,
                        selector,
                        state.get("accessibility_tree"),
                    )
                    if location_result:
                        selector = location_result.get("selector", selector)
                
                await ops.click(selector)
                result = f"已点击: {selector}"
            
            elif action == "fill":
                selector = action_params.get("selector", "")
                value = action_params.get("value", "")
                
                # 尝试视觉定位
                if not selector.startswith(("http", "/", ".", "#", "[", "text=")):
                    visual_grounding = self._get_visual_grounding()
                    location_result = await visual_grounding.locate_element(
                        page,
                        selector,
                        state.get("accessibility_tree"),
                    )
                    if location_result:
                        selector = location_result.get("selector", selector)
                
                await ops.fill(selector, value)
                result = f"已填充 {selector}: {value}"
            
            elif action == "wait":
                selector = action_params.get("selector", "")
                if selector:
                    await ops.wait_for_selector(selector)
                else:
                    await ops.wait_for_load_state()
                result = f"等待完成: {selector or '页面加载'}"
            
            elif action == "screenshot":
                screenshot_bytes = await ops.screenshot()
                result = "截图已保存"
            
            elif action == "complete":
                result = "任务完成"
                state["is_complete"] = True
            
            elif action == "error":
                result = f"操作错误: {action_params.get('error', '未知错误')}"
                state["error"] = result
                state["is_complete"] = True
            
            else:
                result = f"未知动作类型: {action}"
                state["error"] = result
                state["is_complete"] = True
            
            state["action_result"] = result
            
            # 添加到历史
            state["history"].append({
                "action": action,
                "action_params": action_params,
                "result": result,
                "iteration": state["iteration_count"],
            })
            
            logger.info(f"行动完成: {result}")
            
        except Exception as e:
            error_msg = f"行动节点执行失败: {str(e)}"
            logger.error(error_msg)
            state["error"] = error_msg
            state["action_result"] = error_msg
            state["is_complete"] = True
        
        return state
    
    async def verify(self, state: AgentState) -> AgentState:
        """
        验证节点：验证操作结果，判断是否完成任务
        
        Args:
            state: 当前状态
        
        Returns:
            更新后的状态
        """
        logger.info(f"执行验证节点 - 任务: {state['task_id']}")
        
        try:
            page = await self.session_manager.get_page()
            current_url = page.url
            
            # 获取当前状态摘要
            current_state = f"URL: {current_url}, 最后操作: {state.get('action_result', '无')}"
            
            prompt = PromptTemplates.format_react_verify(
                task=state["task"],
                action=state.get("action", ""),
                action_params=state.get("action_params", {}),
                action_result=state.get("action_result", ""),
                current_state=current_state,
            )
            
            # 生成验证结果
            response = await self.gemini_client.generate(prompt)
            
            # 解析 JSON 响应
            try:
                verification_data = json.loads(response)
            except json.JSONDecodeError:
                verification_data = self._extract_json_from_response(response)
            
            state["verification"] = verification_data
            
            # 更新完成状态
            if verification_data.get("completed", False):
                state["is_complete"] = True
                state["final_result"] = verification_data.get("result", "任务完成")
                logger.info("任务已完成")
            else:
                # 检查是否超过最大迭代次数
                state["iteration_count"] += 1
                if state["iteration_count"] >= state["max_iterations"]:
                    state["is_complete"] = True
                    state["error"] = "达到最大迭代次数"
                    logger.warning("达到最大迭代次数，任务终止")
            
            logger.info(f"验证完成 - 完成状态: {state['is_complete']}")
            
        except Exception as e:
            error_msg = f"验证节点执行失败: {str(e)}"
            logger.error(error_msg)
            state["error"] = error_msg
            state["is_complete"] = True
        
        return state
    
    def should_continue(self, state: AgentState) -> str:
        """
        路由节点：决定下一步
        
        Args:
            state: 当前状态
        
        Returns:
            下一步节点名称
        """
        if state.get("is_complete", False):
            return "end"
        
        if state.get("error"):
            return "end"
        
        return "observe"
    
    def _format_history(self, history: List[Dict[str, Any]]) -> str:
        """格式化历史记录"""
        if not history:
            return "无操作历史"
        
        formatted = []
        for item in history[-5:]:  # 只保留最近5条
            formatted.append(
                f"迭代 {item.get('iteration', 0)}: {item.get('action')} - {item.get('result', '')}"
            )
        return "\n".join(formatted)
    
    def _format_accessibility_summary(self, elements: List[Dict[str, Any]]) -> str:
        """格式化可访问性摘要"""
        if not elements:
            return "无可交互元素"
        
        summary = []
        for elem in elements[:10]:  # 限制数量
            role = elem.get("role", "unknown")
            name = elem.get("name", "")
            summary.append(f"- {role}: {name}")
        
        return "\n".join(summary)
    
    def _extract_json_from_response(self, response: str) -> Dict[str, Any]:
        """从响应中提取 JSON（如果响应包含代码块）"""
        import re
        # 尝试提取 JSON 代码块
        json_match = re.search(r'```json\s*(.*?)\s*```', response, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group(1))
            except json.JSONDecodeError:
                pass
        
        # 尝试提取花括号内的内容
        json_match = re.search(r'\{.*\}', response, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group(0))
            except json.JSONDecodeError:
                pass
        
        # 如果都失败，返回默认值
        return {"thought": response, "action": "error", "action_params": {}}
    
    def _get_visual_grounding(self) -> VisualGrounding:
        """获取视觉定位器（延迟初始化）"""
        if self._visual_grounding is None:
            self._visual_grounding = VisualGrounding(self.gemini_client)
        return self._visual_grounding
