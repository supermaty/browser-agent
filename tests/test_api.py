"""API 测试用例"""

import pytest
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def test_root():
    """测试根路径"""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert "name" in data
    assert "version" in data


def test_health_check():
    """测试健康检查"""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"


def test_create_task():
    """测试创建任务"""
    response = client.post(
        "/api/v1/tasks",
        json={
            "task": "打开百度首页",
            "max_iterations": 10,
        }
    )
    assert response.status_code == 202
    data = response.json()
    assert "task_id" in data
    assert data["status"] == "pending"


def test_get_task_status():
    """测试获取任务状态"""
    # 先创建任务
    create_response = client.post(
        "/api/v1/tasks",
        json={"task": "测试任务"},
    )
    task_id = create_response.json()["task_id"]
    
    # 获取状态
    response = client.get(f"/api/v1/tasks/{task_id}")
    assert response.status_code == 200
    data = response.json()
    assert data["task_id"] == task_id
    assert "status" in data


def test_delete_task():
    """测试删除任务"""
    # 先创建任务
    create_response = client.post(
        "/api/v1/tasks",
        json={"task": "测试任务"},
    )
    task_id = create_response.json()["task_id"]
    
    # 删除任务
    response = client.delete(f"/api/v1/tasks/{task_id}")
    assert response.status_code == 204
    
    # 验证任务已删除
    get_response = client.get(f"/api/v1/tasks/{task_id}")
    assert get_response.status_code == 404
