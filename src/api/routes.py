"""FastAPI 路由定义"""

import asyncio
from typing import Dict, Optional
from fastapi import APIRouter, HTTPException, BackgroundTasks, Depends
from fastapi.responses import StreamingResponse
import json

from .schemas import (
    TaskCreateRequest,
    TaskResponse,
    TaskResult,
    TaskStatus,
    ErrorResponse,
)
from ..agent.react_agent import ReactAgent
from ..utils.logger import setup_logger

logger = setup_logger(__name__)

router = APIRouter(prefix="/api/v1", tags=["tasks"])

# 任务存储（内存中，实际应用中应使用 Redis 或数据库）
_task_store: Dict[str, Dict] = {}


@router.post("/tasks", response_model=TaskResponse, status_code=202)
async def create_task(
    request: TaskCreateRequest,
    background_tasks: BackgroundTasks,
) -> TaskResponse:
    """
    创建新任务
    
    Args:
        request: 任务创建请求
        background_tasks: FastAPI 后台任务
    
    Returns:
        任务响应
    """
    try:
        # 创建 Agent
        agent = ReactAgent()
        task_id = agent.task_id
        
        # 存储任务信息
        _task_store[task_id] = {
            "task_id": task_id,
            "task": request.task,
            "status": "pending",
            "agent": agent,
            "config": request.config or {},
            "max_iterations": request.max_iterations,
        }
        
        # 添加后台任务
        background_tasks.add_task(
            execute_task,
            task_id,
            request.task,
            request.max_iterations,
            request.credentials,
        )
        
        logger.info(f"任务创建: {task_id}")
        
        return TaskResponse(
            task_id=task_id,
            status="pending",
            message="任务已创建，正在处理",
        )
    except Exception as e:
        logger.error(f"创建任务失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/tasks/{task_id}", response_model=TaskStatus)
async def get_task_status(task_id: str) -> TaskStatus:
    """
    获取任务状态
    
    Args:
        task_id: 任务 ID
    
    Returns:
        任务状态
    """
    if task_id not in _task_store:
        raise HTTPException(status_code=404, detail=f"任务不存在: {task_id}")
    
    task_info = _task_store[task_id]
    status = task_info.get("status", "unknown")
    
    # 计算进度
    iteration = task_info.get("iteration", 0)
    max_iterations = task_info.get("max_iterations", 50)
    progress = min(iteration / max_iterations, 1.0) if max_iterations > 0 else 0.0
    
    return TaskStatus(
        task_id=task_id,
        status=status,
        progress=progress,
        current_action=task_info.get("current_action"),
        iteration=iteration,
        max_iterations=max_iterations,
    )


@router.get("/tasks/{task_id}/result", response_model=TaskResult)
async def get_task_result(task_id: str) -> TaskResult:
    """
    获取任务结果
    
    Args:
        task_id: 任务 ID
    
    Returns:
        任务结果
    """
    if task_id not in _task_store:
        raise HTTPException(status_code=404, detail=f"任务不存在: {task_id}")
    
    task_info = _task_store[task_id]
    status = task_info.get("status", "unknown")
    
    if status == "running" or status == "pending":
        raise HTTPException(
            status_code=400,
            detail=f"任务尚未完成，当前状态: {status}",
        )
    
    result = task_info.get("result")
    if result is None:
        raise HTTPException(status_code=404, detail="任务结果不存在")
    
    return TaskResult(**result)


@router.get("/tasks/{task_id}/stream")
async def stream_task_progress(task_id: str):
    """
    流式获取任务进度
    
    Args:
        task_id: 任务 ID
    
    Returns:
        Server-Sent Events 流
    """
    if task_id not in _task_store:
        raise HTTPException(status_code=404, detail=f"任务不存在: {task_id}")
    
    async def event_generator():
        """事件生成器"""
        task_info = _task_store.get(task_id)
        if not task_info:
            yield f"data: {json.dumps({'error': '任务不存在'})}\n\n"
            return
        
        last_status = None
        while True:
            current_status = task_info.get("status")
            
            # 如果状态改变，发送更新
            if current_status != last_status:
                status_data = {
                    'status': current_status,
                    'iteration': task_info.get('iteration', 0),
                    'current_action': task_info.get('current_action'),
                }
                yield f"data: {json.dumps(status_data)}\n\n"
                last_status = current_status
            
            # 如果任务完成，发送最终结果并退出
            if current_status in ["completed", "failed"]:
                result = task_info.get("result")
                if result:
                    yield f"data: {json.dumps({'result': result})}\n\n"
                break
            
            # 等待一段时间后继续检查
            await asyncio.sleep(1)
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
    )


@router.delete("/tasks/{task_id}", status_code=204)
async def delete_task(task_id: str):
    """
    删除/取消任务
    
    Args:
        task_id: 任务 ID
    """
    if task_id not in _task_store:
        raise HTTPException(status_code=404, detail=f"任务不存在: {task_id}")
    
    task_info = _task_store[task_id]
    status = task_info.get("status")
    
    # 如果任务正在运行，尝试取消
    if status == "running":
        # 注意：实际应用中需要实现任务取消机制
        logger.warning(f"尝试取消运行中的任务: {task_id}")
    
    # 清理 Agent
    agent = task_info.get("agent")
    if agent:
        try:
            await agent.close()
        except Exception as e:
            logger.error(f"关闭 Agent 失败: {e}")
    
    # 从存储中删除
    del _task_store[task_id]
    
    logger.info(f"任务已删除: {task_id}")
    return None


async def execute_task(
    task_id: str,
    task: str,
    max_iterations: int,
    credentials: Optional[Dict] = None,
):
    """
    执行任务（后台任务）
    
    Args:
        task_id: 任务 ID
        task: 任务描述
        max_iterations: 最大迭代次数
        credentials: 登录凭证
    """
    if task_id not in _task_store:
        logger.error(f"任务不存在: {task_id}")
        return
    
    task_info = _task_store[task_id]
    task_info["status"] = "running"
    
    try:
        agent = task_info["agent"]
        
        # 如果有凭证，可以注入到任务描述中（简化处理）
        if credentials:
            # 实际应用中应该更安全地处理凭证
            logger.info("使用提供的凭证")
        
        # 执行任务
        result = await agent.run(
            task=task,
            max_iterations=max_iterations,
        )
        
        # 更新任务状态和结果
        task_info["status"] = "completed" if result.get("completed") else "failed"
        task_info["result"] = result
        
        logger.info(f"任务执行完成: {task_id}, 状态: {task_info['status']}")
        
    except Exception as e:
        error_msg = f"任务执行失败: {str(e)}"
        logger.error(error_msg, exc_info=True)
        task_info["status"] = "failed"
        task_info["result"] = {
            "task_id": task_id,
            "completed": False,
            "error": error_msg,
            "iteration_count": 0,
            "history": [],
        }
