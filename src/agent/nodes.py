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
from ..utils.url_extractor import URLExtractor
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
        self.url_extractor = URLExtractor(gemini_client)
        # VisualGrounding 延迟初始化，避免循环依赖
        self._visual_grounding = None
    
    async def extract_target_url(self, state: AgentState) -> AgentState:
        """
        提取目标 URL 节点：从任务描述中提取或推断目标网站 URL
        
        Args:
            state: 当前状态
        
        Returns:
            更新后的状态
        """
        logger.info(f"执行 URL 提取节点 - 任务: {state['task_id']}")
        
        try:
            task = state.get("task", "")
            
            # 如果已经有 target_url，跳过
            if state.get("target_url"):
                logger.info(f"已有目标 URL: {state['target_url']}")
                return state
            
            # 提取 URL（先尝试同步方法）
            target_url = self.url_extractor._extract_direct_url(task)
            
            if not target_url:
                # 尝试从网站映射表中查找
                target_url = self.url_extractor._extract_from_website_map(task)
            
            if not target_url:
                # 如果直接提取失败，尝试使用 LLM 推断（异步）
                target_url = await self.url_extractor._infer_url_with_llm(task)
            
            if target_url:
                state["target_url"] = target_url
                logger.info(f"提取到目标 URL: {target_url}")
                
                # 如果当前没有在目标页面，自动导航
                current_url = state.get("current_url", "")
                if current_url != target_url:
                    logger.info(f"当前 URL ({current_url}) 与目标 URL ({target_url}) 不同，将导航到目标页面")
                    # 设置初始导航动作
                    state["action"] = "navigate"
                    state["action_params"] = {"url": target_url}
            else:
                logger.warning("无法从任务中提取目标 URL，将在后续步骤中尝试推断")
                state["target_url"] = None
            
        except Exception as e:
            error_msg = f"URL 提取节点执行失败: {str(e)}"
            logger.error(error_msg)
            state["error"] = error_msg
        
        return state
    
    async def observe(self, state: AgentState) -> AgentState:
        """
        观察节点：获取当前页面状态
        
        Args:
            state: 当前状态
        
        Returns:
            更新后的状态
        """
        logger.info(f"执行Observe节点 - 任务: {state['task_id']}")
        
        try:
            page = await self.session_manager.get_page()
            
            # 1. 获取当前 URL
            current_url = page.url
            state["current_url"] = current_url
            logger.info(f"当前 URL: {current_url}")
            
            # # 如果当前 URL 为空或 about:blank，且有目标 URL，则直接导航到目标 URL
            # if (not current_url or current_url.strip() == "" or current_url == "about:blank"):
            #     target_url = state.get("target_url")
            #     if target_url:
            #         logger.info(f"当前 URL 为空，直接导航到目标 URL: {target_url}")
            #         state["action"] = "navigate"
            #         state["action_params"] = {"url": target_url}
            #         state["observation"] = f"当前页面为空，将导航到目标 URL: {target_url}"
            #         return state
            #     else:
            #         logger.warning("当前 URL 为空，但未设置目标 URL，继续观察空白页面")
            
            # 2. 截图
            screenshot_bytes = await self.screenshot_service.capture(page, full_page=True)
            screenshot_base64 = self.screenshot_service.to_base64(screenshot_bytes)
            state["screenshot"] = screenshot_base64
            
            # 2.1. 保存截图到本地目录（用于调试）
            task_id = state.get("task_id", "unknown")
            iteration = state.get("iteration_count", 0)
            self.screenshot_service.save_screenshot(
                screenshot_bytes=screenshot_bytes,
                task_id=task_id,
                iteration=iteration,
                current_url=current_url,
            )
            
            # 3. 获取可访问性树（从 DOM 提取）
            # 确保页面已加载完成
            try:
                await page.wait_for_load_state("networkidle", timeout=5000)
            except Exception as e:
                logger.debug(f"等待网络空闲超时: {e}，继续执行")
            
            accessibility_tree = await self.accessibility_parser.get_snapshot(page)
            state["accessibility_tree"] = accessibility_tree
            
            # 检查可访问性树是否为空
            if not accessibility_tree or accessibility_tree == {}:
                logger.warning("可访问性树为空，可能需要检查页面加载状态")
            
            # 4. 提取关键信息摘要
            interactive_elements = self.accessibility_parser.extract_interactive_elements(
                accessibility_tree
            )
            
            logger.info(f"提取到 {len(interactive_elements)} 个可交互元素")
            
            # 记录可访问性树的结构信息（用于调试）
            if accessibility_tree and accessibility_tree != {}:
                tree_role = accessibility_tree.get("role", "unknown")
                tree_name = accessibility_tree.get("name", "")
                children_count = len(accessibility_tree.get("children", []))
                logger.debug(f"可访问性树结构 - role: {tree_role}, name: {tree_name[:50]}, children: {children_count}")
            
            # 5. 使用 LLM 分析页面状态
            accessibility_summary = self._format_accessibility_summary(interactive_elements)
            
            # 记录可访问性摘要的前几个元素（用于调试）
            if interactive_elements:
                logger.debug(f"可访问性摘要预览: {accessibility_summary[:200]}...")
            
            # 规范化输入，防止特殊字符导致编码问题
            task_normalized = self.gemini_client._normalize_prompt(state.get("task", ""))
            accessibility_summary_normalized = self.gemini_client._normalize_prompt(accessibility_summary)
            
            prompt = PromptTemplates.format_react_observe(
                task=task_normalized,
                screenshot_desc="已获取页面截图",
                accessibility_summary=accessibility_summary_normalized,
                url=current_url,
            )
            
            # 由于是视觉分析，需要传入截图
            observation = await self.gemini_client.generate_with_vision(
                prompt=prompt,
                image_base64=screenshot_base64,
            )
            
            # 规范化 LLM 返回的 observation，因为它可能包含特殊字符
            observation_normalized = self.gemini_client._normalize_prompt(observation)
            state["observation"] = observation_normalized
            logger.info(f"Observe完成: {observation[:100]}...")
            
        except Exception as e:
            error_msg = f"Observe节点执行失败: {str(e)}"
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
        logger.info(f"执行Think节点 - 任务: {state['task_id']}")
        
        try:
            # 构建历史记录
            history_str = self._format_history(state["history"])
            
            # 规范化输入，防止特殊字符导致编码问题
            # observation 可能包含 LLM 返回的特殊字符（如中文引号）
            observation_normalized = self.gemini_client._normalize_prompt(state.get("observation", ""))
            task_normalized = self.gemini_client._normalize_prompt(state.get("task", ""))
            history_normalized = self.gemini_client._normalize_prompt(history_str)
            current_url_normalized = state.get("current_url", "")  # URL 通常不需要规范化
            
            prompt = PromptTemplates.format_react_think(
                task=task_normalized,
                observation=observation_normalized,
                history=history_normalized,
                target_url=state.get("target_url"),
                current_url=current_url_normalized,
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
            
            logger.info(f"Think完成 - 动作: {state['action']}")
            
        except Exception as e:
            error_msg = f"Think节点执行失败: {str(e)}"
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
        logger.info(f"执行Act节点 - 动作: {state['action']} - 任务: {state['task_id']}")
        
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
            
            logger.info(f"Act {action} 完成: {result}")
            
        except Exception as e:
            error_msg = f"Act节点 {action} 执行失败: {str(e)}"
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
        logger.info(f"执行Verify节点 - 任务: {state['task_id']}")
        
        try:
            page = await self.session_manager.get_page()
            current_url = page.url
            
            # 获取当前状态摘要
            current_state = f"URL: {current_url}, 最后操作: {state.get('action_result', '无')}"
            
            # 规范化输入，防止特殊字符导致编码问题
            task_normalized = self.gemini_client._normalize_prompt(state.get("task", ""))
            action_normalized = self.gemini_client._normalize_prompt(state.get("action", ""))
            action_result_normalized = self.gemini_client._normalize_prompt(state.get("action_result", ""))
            current_state_normalized = self.gemini_client._normalize_prompt(current_state)
            
            # action_params 需要特殊处理（字典 -> JSON）
            action_params = state.get("action_params", {})
            
            prompt = PromptTemplates.format_react_verify(
                task=task_normalized,
                action=action_normalized,
                action_params=action_params,
                action_result=action_result_normalized,
                current_state=current_state_normalized,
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
            error_msg = f"Verify节点执行失败: {str(e)}"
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
        
        return "act"
    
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
