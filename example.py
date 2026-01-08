"""使用示例脚本"""

import asyncio
import os
from src.agent.react_agent import ReactAgent
from src.utils.logger import setup_logger

logger = setup_logger(__name__)


async def main():
    """主函数"""
    # 确保设置了 API Key
    if not os.getenv("GEMINI_API_KEY"):
        print("错误: 请设置 GEMINI_API_KEY 环境变量")
        return
    
    # 创建 Agent
    agent = ReactAgent()
    
    # 执行任务
    task = "打开百度首页 https://www.baidu.com，搜索 'Python'，点击第一个搜索结果"
    
    print(f"开始执行任务: {task}")
    result = await agent.run(task, max_iterations=20)
    
    # 输出结果
    print("\n执行结果:")
    print(f"任务 ID: {result['task_id']}")
    print(f"是否完成: {result['completed']}")
    print(f"迭代次数: {result['iteration_count']}")
    if result.get('error'):
        print(f"错误: {result['error']}")
    if result.get('final_result'):
        print(f"最终结果: {result['final_result']}")
    print(f"\n操作历史:")
    for i, action in enumerate(result.get('history', []), 1):
        print(f"  {i}. {action.get('action')}: {action.get('result', '')}")
    
    # 关闭 Agent
    await agent.close()


if __name__ == "__main__":
    asyncio.run(main())
