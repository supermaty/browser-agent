"""提示词模板模块"""

from typing import Optional


class PromptTemplates:
    """提示词模板"""


    REACT_OBSERVE = """你是一个浏览器自动化助手。当前任务：{task}

    请观察当前页面状态：
    - 页面截图：{screenshot_description}
    - 可访问性树：{accessibility_tree_summary}
    - 页面 URL：{current_url}

    请分析当前页面，识别关键元素和状态。"""

    
    REACT_VERIFY = """验证上一步操作的结果。

    执行的操作：{action}
    操作参数：{action_params}
    操作结果：{action_result}
    当前页面状态：{current_state}

    任务目标：{task}

    请判断：
    1. 操作是否成功执行？
    2. 是否已经完成任务？
    3. 如果未完成，还需要什么步骤？

    请以 JSON 格式返回：
    {{
        "success": true/false,
        "completed": true/false,
        "error": "如果有错误，错误信息",
        "next_step": "下一步建议（如果未完成）",
        "result": "如果完成，任务结果摘要"
    }}"""


    REACT_THINK = """基于你的观察，请思考下一步应该执行什么操作。

    当前任务：{task}
    目标 URL：{target_url}
    当前 URL：{current_url}
    观察结果：{observation}
    历史操作：{history}

    请以 JSON 格式返回你的思考过程和下一步操作：
    {{
        "thought": "你的思考过程",
        "action": "下一步动作类型 (navigate, click, fill, wait, screenshot, complete, error)",
        "action_params": {{
            "selector": "CSS 选择器或元素描述",
            "value": "如果是 fill 操作，填写的内容",
            "url": "如果是 navigate 操作，目标 URL（如果已有目标 URL，优先使用目标 URL）"
        }},
        "reasoning": "为什么选择这个操作"
    }}"""


    ELEMENT_LOCATION = """分析页面截图，找到以下元素：{element_description}

    可用的可交互元素：
    {elements_list}

    请返回元素的定位信息（CSS 选择器或元素描述）。"""

    TASK_PLANNING = """分析任务并制定执行计划。

    任务：{task}

    请将任务分解为多个步骤，每个步骤应该是：
    1. 一个明确的动作（导航、点击、输入等）
    2. 目标的清晰描述

    请以 JSON 格式返回步骤列表：
    {{
        "steps": [
            {{
                "step": 1,
                "action": "动作类型",
                "description": "步骤描述",
                "target": "目标元素或 URL"
            }}
        ]
    }}"""

    @staticmethod
    def format_react_observe(task: str, screenshot_desc: str, accessibility_summary: str, url: str) -> str:
        """格式化观察提示词"""
        return PromptTemplates.REACT_OBSERVE.format(
            task=task,
            screenshot_description=screenshot_desc,
            accessibility_tree_summary=accessibility_summary,
            current_url=url,
        )
    
    @staticmethod
    def format_react_think(
        task: str, 
        observation: str, 
        history: str,
        target_url: Optional[str] = None,
        current_url: str = "",
    ) -> str:
        """格式化思考提示词"""
        return PromptTemplates.REACT_THINK.format(
            task=task,
            target_url=target_url or "未指定",
            current_url=current_url or "未打开页面",
            observation=observation,
            history=history or "无",
        )
    
    @staticmethod
    def format_react_verify(task: str, action: str, action_params: dict, action_result: str, current_state: str) -> str:
        """格式化验证提示词"""
        import json
        # 使用 ensure_ascii=True 确保 JSON 中的非 ASCII 字符被转义
        # 这样可以避免编码问题
        return PromptTemplates.REACT_VERIFY.format(
            task=task,
            action=action,
            action_params=json.dumps(action_params, ensure_ascii=True),
            action_result=action_result,
            current_state=current_state,
        )
    
    @staticmethod
    def format_element_location(element_description: str, elements_list: str) -> str:
        """格式化元素定位提示词"""
        return PromptTemplates.ELEMENT_LOCATION.format(
            element_description=element_description,
            elements_list=elements_list,
        )
    
    @staticmethod
    def format_task_planning(task: str) -> str:
        """格式化任务规划提示词"""
        return PromptTemplates.TASK_PLANNING.format(task=task)
