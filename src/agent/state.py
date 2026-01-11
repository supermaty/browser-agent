"""LangGraph State 定义"""

from typing import TypedDict, List, Optional, Dict, Any
from langgraph.graph.message import add_messages


class AgentState(TypedDict):
    """Agent 状态定义"""
    
    # 任务相关
    task: str  # 原始任务描述
    task_id: str  # 任务 ID
    target_url: Optional[str]  # 从任务中提取的目标 URL
    
    # 观察相关
    observation: str  # 当前观察结果（文本描述）
    screenshot: Optional[str]  # 截图 Base64 编码（可选）
    accessibility_tree: Optional[Dict[str, Any]]  # 可访问性树
    current_url: str  # 当前页面 URL
    
    # 思考相关
    thought: str  # 当前思考过程
    action: Optional[str]  # 待执行动作类型
    action_params: Optional[Dict[str, Any]]  # 动作参数
    
    # 执行相关
    action_result: Optional[str]  # 动作执行结果
    error: Optional[str]  # 错误信息
    
    # 历史记录
    history: List[Dict[str, Any]]  # 操作历史
    
    # 验证相关
    verification: Optional[Dict[str, Any]]  # 验证结果
    is_complete: bool  # 任务是否完成
    final_result: Optional[str]  # 最终结果
    
    # 迭代计数
    iteration_count: int  # ReAct 循环迭代次数
    max_iterations: int  # 最大迭代次数
