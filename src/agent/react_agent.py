"""ReAct Agent 主类 - LangGraph StateGraph 实现"""

from src.agent.state import AgentState
import uuid
from pathlib import Path
from typing import Dict, Any, Optional
from langgraph.graph import StateGraph, END

from .state import AgentState
from .nodes import ReactNodes
from ..playwright_wrapper.session_manager import SessionManager
from ..llm.gemini_client import GeminiClient
from ..utils.logger import setup_logger
from ..utils.config import get_config

logger = setup_logger(__name__)

# 导入 checkpointer（LangGraph 0.x 版本的导入方式）
SqliteSaver = None
MemorySaver = None

try:
    # LangGraph 0.x 版本的导入路径
    from langgraph.checkpoint.memory import MemorySaver
    try:
        from langgraph.checkpoint.sqlite import SqliteSaver
        logger.debug("成功从 langgraph.checkpoint 导入 SqliteSaver 和 MemorySaver")
    except ImportError:
        logger.warning("无法导入 SqliteSaver，将只使用 MemorySaver")
        SqliteSaver = None
except ImportError:
    # 尝试其他可能的导入路径
    try:
        from langgraph.checkpoint import MemorySaver, SqliteSaver
        logger.debug("成功从 langgraph.checkpoint 导入")
    except ImportError:
        logger.error("无法导入任何 checkpointer，状态持久化功能将不可用")
        MemorySaver = None
        SqliteSaver = None


class ReactAgent:
    """ReAct Agent - 浏览器自动化智能体"""
    
    def __init__(self, task_id: Optional[str] = None):
        """
        初始化 ReAct Agent
        
        Args:
            task_id: 任务 ID，如果不提供则自动生成
        """
        self.task_id = task_id or str(uuid.uuid4())
        self.config = get_config()
        self.langgraph_config = self.config.get_langgraph_config()
        
        # 初始化会话管理器
        self.session_manager = SessionManager(self.task_id)
        
        # 初始化 Gemini 客户端
        self.gemini_client = GeminiClient()
        
        # 初始化 ReAct 节点
        self.react_nodes = ReactNodes(
            session_manager=self.session_manager,
            gemini_client=self.gemini_client,
        )
        
        # 构建状态图
        self.graph = self._build_graph()
        
        # 配置检查点保存器
        self.checkpointer = self._setup_checkpointer()
        
        # 编译图（带检查点，如果可用）
        if self.checkpointer is not None:
            self.app = self.graph.compile(checkpointer=self.checkpointer)
        else:
            logger.warning("未配置 checkpointer，图将在无检查点模式下运行")
            self.app = self.graph.compile()
        
        logger.info(f"ReAct Agent 初始化完成: {self.task_id}")
    
    def _build_graph(self) -> StateGraph:
        """构建状态图"""
        # 创建状态图
        workflow = StateGraph[AgentState, None, AgentState, AgentState](AgentState)
        
        # 添加节点（按执行顺序）
        workflow.add_node("extract_url", self.react_nodes.extract_target_url)
        workflow.add_node("observe", self.react_nodes.observe)
        workflow.add_node("think", self.react_nodes.think)
        workflow.add_node("act", self.react_nodes.act)
        workflow.add_node("verify", self.react_nodes.verify)
        
        # 设置入口点（从 URL 提取开始）
        workflow.set_entry_point("extract_url")
        
        # 添加边
        workflow.add_edge("extract_url", "act")  # 提取 URL 后执行动作
        workflow.add_edge("act", "observe")
        workflow.add_edge("observe", "think")
        # workflow.add_edge("think", "act")
        # workflow.add_edge("act", "verify")
        
        # 添加条件边（路由）
        workflow.add_conditional_edges(
            "think",
            self.react_nodes.should_continue,
            {
                "act": "act",  # 继续循环
                "end": END,  # 结束
            }
        )
        
        return workflow
    
    def _setup_checkpointer(self):
        """设置检查点保存器"""
        use_sqlite = self.langgraph_config.get("use_sqlite", True)
        
        if use_sqlite and SqliteSaver is not None:
            try:
                checkpoint_dir = Path(self.langgraph_config.get("checkpoint_dir", "./state/checkpoints"))
                checkpoint_dir.mkdir(parents=True, exist_ok=True)
                
                checkpoint_db = checkpoint_dir / f"{self.task_id}.db"
                
                # 尝试不同的 SqliteSaver 初始化方式
                try:
                    checkpointer = SqliteSaver.from_conn_string(str(checkpoint_db))
                except (AttributeError, TypeError):
                    # 如果 from_conn_string 不存在，尝试直接实例化
                    try:
                        checkpointer = SqliteSaver(checkpoint_db)
                    except:
                        # 最后尝试使用路径字符串
                        checkpointer = SqliteSaver(str(checkpoint_db))
                
                logger.info(f"使用 SQLite 检查点: {checkpoint_db}")
                return checkpointer
            except Exception as e:
                logger.warning(f"无法初始化 SQLite 检查点，回退到内存: {e}")
        
        # 使用内存检查点
        if MemorySaver is None:
            logger.error("无法使用任何 checkpointer，状态持久化功能不可用")
            return None
        
        checkpointer = MemorySaver()
        logger.info("使用内存检查点")
        return checkpointer
    
    async def initialize_session(self):
        """初始化浏览器会话"""
        await self.session_manager.initialize()
    
    async def run(
        self,
        task: str,
        max_iterations: int = 50,
        thread_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        运行任务
        
        Args:
            task: 任务描述
            max_iterations: 最大迭代次数
            thread_id: 线程 ID（用于检查点），如果不提供则使用 task_id
        
        Returns:
            执行结果
        """
        if thread_id is None:
            thread_id = self.task_id
        
        logger.info(f"开始执行任务: {task} (ID: {self.task_id})")
        
        # 初始化会话
        await self.initialize_session()
        
        try:
            # 初始化状态
            initial_state: AgentState = {
                "task": task,
                "task_id": self.task_id,
                "target_url": None,  # 将在 extract_url 节点中提取
                "observation": "",
                "screenshot": None,
                "accessibility_tree": None,
                "current_url": "",
                "thought": "",
                "action": None,
                "action_params": None,
                "action_result": None,
                "error": None,
                "history": [],
                "verification": None,
                "is_complete": False,
                "final_result": None,
                "iteration_count": 0,
                "max_iterations": max_iterations,
            }
            
            # 配置检查点配置
            config = {
                "configurable": {
                    "thread_id": thread_id,
                }
            }
            
            # 运行图（流式执行）
            final_state = initial_state
            async for state in self.app.astream(initial_state, config):
                # 获取最后一个节点的输出
                for node_name, node_state in state.items():
                    final_state = node_state
                    logger.debug(f"节点 {node_name} 完成")
            
            # 获取最终状态（如果需要）
            if not final_state.get("is_complete"):
                # 尝试从检查点获取最新状态
                try:
                    current_state = await self.get_state(thread_id)
                    if current_state:
                        final_state = current_state
                except:
                    pass
            
            # 构建结果
            result = {
                "task_id": self.task_id,
                "completed": final_state.get("is_complete", False),
                "final_result": final_state.get("final_result"),
                "error": final_state.get("error"),
                "iteration_count": final_state.get("iteration_count", 0),
                "history": final_state.get("history", []),
            }
            
            logger.info(f"任务执行完成: {self.task_id}")
            return result
            
        except Exception as e:
            error_msg = f"任务执行失败: {str(e)}"
            logger.error(error_msg, exc_info=True)
            return {
                "task_id": self.task_id,
                "completed": False,
                "error": error_msg,
                "iteration_count": 0,
                "history": [],
            }
        finally:
            # 清理会话
            await self.session_manager.close()
    
    async def get_state(
        self,
        thread_id: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        获取当前状态（从检查点恢复）
        
        Args:
            thread_id: 线程 ID
        
        Returns:
            当前状态，如果不存在则返回 None
        """
        if thread_id is None:
            thread_id = self.task_id
        
        config = {
            "configurable": {
                "thread_id": thread_id,
            }
        }
        
        try:
            state = self.app.get_state(config)
            return state.values if state.values else None
        except Exception as e:
            logger.error(f"获取状态失败: {e}")
            return None
    
    async def close(self):
        """关闭 Agent 和会话"""
        await self.session_manager.close()
