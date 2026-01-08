"""API 请求/响应模型"""

from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field


class TaskCreateRequest(BaseModel):
    """创建任务请求"""
    task: str = Field(..., description="任务描述", example="打开小书，使用我的账号密码登陆")
    credentials: Optional[Dict[str, str]] = Field(None, description="登录凭证（如用户名密码）")
    max_iterations: int = Field(50, description="最大迭代次数", ge=1, le=100)
    config: Optional[Dict[str, Any]] = Field(None, description="额外配置")


class TaskResponse(BaseModel):
    """任务响应"""
    task_id: str = Field(..., description="任务 ID")
    status: str = Field(..., description="任务状态: pending, running, completed, failed")
    message: Optional[str] = Field(None, description="状态消息")


class TaskResult(BaseModel):
    """任务结果"""
    task_id: str = Field(..., description="任务 ID")
    completed: bool = Field(..., description="是否完成")
    final_result: Optional[str] = Field(None, description="最终结果")
    error: Optional[str] = Field(None, description="错误信息")
    iteration_count: int = Field(..., description="迭代次数")
    history: List[Dict[str, Any]] = Field(default_factory=list, description="操作历史")


class TaskStatus(BaseModel):
    """任务状态"""
    task_id: str = Field(..., description="任务 ID")
    status: str = Field(..., description="任务状态")
    progress: float = Field(0.0, description="进度 (0-1)", ge=0.0, le=1.0)
    current_action: Optional[str] = Field(None, description="当前动作")
    iteration: int = Field(0, description="当前迭代次数")
    max_iterations: int = Field(50, description="最大迭代次数")


class ErrorResponse(BaseModel):
    """错误响应"""
    error: str = Field(..., description="错误信息")
    detail: Optional[str] = Field(None, description="错误详情")
    task_id: Optional[str] = Field(None, description="相关任务 ID")
