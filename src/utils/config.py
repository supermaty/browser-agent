"""配置加载模块"""

import os
from pathlib import Path
from typing import Any, Dict, Optional
import yaml

try:
    from dotenv import load_dotenv
    DOTENV_AVAILABLE = True
except ImportError:
    DOTENV_AVAILABLE = False


class Config:
    """配置管理类"""
    
    def __init__(self, config_path: Optional[str] = None):
        """
        初始化配置
        
        Args:
            config_path: 配置文件路径，默认为 config/config.yaml
        """
        if config_path is None:
            config_path = Path(__file__).parent.parent.parent / "config" / "config.yaml"
        
        self.config_path = Path(config_path)
        self._config: Dict[str, Any] = {}
        
        # 加载 .env 文件（如果存在）
        self._load_dotenv()
        
        self.load()
    
    def _load_dotenv(self) -> None:
        """加载 .env 文件"""
        if not DOTENV_AVAILABLE:
            return
        
        # 查找项目根目录
        project_root = Path(__file__).parent.parent.parent
        env_file = project_root / ".env"
        
        if env_file.exists():
            load_dotenv(dotenv_path=env_file, override=False)  # override=False 表示不覆盖已存在的环境变量
            print(f"已加载 .env 文件: {env_file}")
        else:
            # 也尝试在当前工作目录查找
            cwd_env = Path.cwd() / ".env"
            if cwd_env.exists():
                load_dotenv(dotenv_path=cwd_env, override=False)
                print(f"已加载 .env 文件: {cwd_env}")
    
    def load(self) -> None:
        """加载配置文件"""
        if not self.config_path.exists():
            # 尝试加载示例配置
            example_path = self.config_path.parent / "config.yaml.example"
            if example_path.exists():
                self.config_path = example_path
                print(f"警告: 配置文件不存在，使用示例配置: {example_path}")
            else:
                print(f"警告: 配置文件不存在: {self.config_path}")
                self._config = {}
                return
        
        with open(self.config_path, 'r', encoding='utf-8') as f:
            self._config = yaml.safe_load(f) or {}
        
        # 处理环境变量替换（将返回值赋回 _config）
        self._config = self._resolve_env_vars(self._config)
    
    def _resolve_env_vars(self, obj: Any) -> Any:
        """递归解析环境变量"""
        if isinstance(obj, dict):
            return {k: self._resolve_env_vars(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [self._resolve_env_vars(item) for item in obj]
        elif isinstance(obj, str) and obj.startswith("${") and obj.endswith("}"):
            env_key = obj[2:-1]
            return os.getenv(env_key, obj)
        return obj
    
    @staticmethod
    def _strip_quotes(value: str) -> str:
        """清理字符串首尾的引号（包括中文引号和英文引号）"""
        if not isinstance(value, str):
            return value
        value = value.strip()
        # 中文引号对（左双引号和右双引号）
        if (value.startswith('"') and value.endswith('"')) or (value.startswith('"') and value.endswith('"')):
            return value[1:-1]
        # 英文引号对
        elif (value.startswith("'") and value.endswith("'")):
            return value[1:-1]
        return value
    
    def get(self, key: str, default: Any = None) -> Any:
        """
        获取配置值（支持点号分隔的嵌套键）
        
        Args:
            key: 配置键，支持嵌套如 "gemini.api_key"
            default: 默认值
        
        Returns:
            配置值
        """
        keys = key.split('.')
        value = self._config
        
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
                if value is None:
                    return default
            else:
                return default
        
        return value if value is not None else default
    
    def get_gemini_config(self) -> Dict[str, Any]:
        """获取 Gemini 配置"""
        api_key = self.get("gemini.api_key")
        # 清理 API key 中的引号（防御性编程，防止配置文件中使用了中文引号等）
        if api_key:
            api_key = self._strip_quotes(api_key)
        
        return {
            "api_key": api_key,
            "model": self.get("gemini.model", "gemini-3-pro-preview"),  # gemini-3-pro-preview 或 gemini-3-flash
            "temperature": self.get("gemini.temperature", 0.7),
            "max_tokens": self.get("gemini.max_tokens", 4096),
            "base_url": self.get("gemini.base_url"),  # OpenAI 兼容端点（可选）
            "thinking_level": self.get("gemini.thinking_level", "high"),  # low, medium, high（Gemini 3 特有，通过 extra_body 传递）
        }
    
    def get_playwright_config(self) -> Dict[str, Any]:
        """获取 Playwright 配置"""
        return {
            "headless": self.get("playwright.headless", True),
            "browser": self.get("playwright.browser", "chromium"),
            "timeout": self.get("playwright.timeout", 30000),
            "viewport": self.get("playwright.viewport", {"width": 1920, "height": 1080}),
            "user_agent": self.get("playwright.user_agent", ""),
            "max_concurrent_sessions": self.get("playwright.max_concurrent_sessions", 10),
        }
    
    def get_langgraph_config(self) -> Dict[str, Any]:
        """获取 LangGraph 配置"""
        return {
            "checkpoint_dir": self.get("langgraph.checkpoint_dir", "./state/checkpoints"),
            "use_sqlite": self.get("langgraph.use_sqlite", True),
        }
    
    def get_behavior_config(self) -> Dict[str, Any]:
        """获取行为模拟配置"""
        return {
            "min_delay": self.get("behavior.min_delay", 0.5),
            "max_delay": self.get("behavior.max_delay", 2.0),
            "mouse_trajectory": self.get("behavior.mouse_trajectory", True),
            "random_scroll": self.get("behavior.random_scroll", True),
        }
    
    def get_vision_config(self) -> Dict[str, Any]:
        """获取视觉处理配置"""
        return {
            "screenshot_format": self.get("vision.screenshot_format", "png"),
            "screenshot_quality": self.get("vision.screenshot_quality", 90),
            "max_screenshot_size": self.get("vision.max_screenshot_size", 4096),
        }
    
    def get_api_config(self) -> Dict[str, Any]:
        """获取 API 配置"""
        return {
            "host": self.get("api.host", "0.0.0.0"),
            "port": self.get("api.port", 8090),
            "workers": self.get("api.workers", 4),
            "max_task_timeout": self.get("api.max_task_timeout", 3600),
        }
    
    def get_logging_config(self) -> Dict[str, Any]:
        """获取日志配置"""
        return {
            "level": self.get("logging.level", "INFO"),
            "format": self.get("logging.format", "%(asctime)s - %(name)s - %(levelname)s - %(message)s"),
            "file": self.get("logging.file", "logs/browser-agent.log"),
        }


# 全局配置实例
_config_instance: Optional[Config] = None


def get_config(config_path: Optional[str] = None) -> Config:
    """
    获取全局配置实例（单例模式）
    
    Args:
        config_path: 配置文件路径（首次调用时有效）
    
    Returns:
        配置实例
    """
    global _config_instance
    if _config_instance is None:
        _config_instance = Config(config_path)
    return _config_instance
