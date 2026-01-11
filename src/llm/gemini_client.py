"""Gemini 3 客户端封装 - 使用 OpenAI 兼容 API"""

import base64
from typing import Optional, Dict, Any, List
from io import BytesIO

try:
    from openai import AsyncOpenAI
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False

from ..utils.logger import setup_logger
from ..utils.config import get_config

logger = setup_logger(__name__)


class GeminiClient:
    """Gemini 3 客户端 - 使用 OpenAI 兼容 API"""
    
    @staticmethod
    def _normalize_prompt(prompt: str) -> str:
        """
        规范化 prompt 字符串，将特殊 Unicode 字符替换为 ASCII 等价字符
        
        Args:
            prompt: 原始 prompt 字符串
        
        Returns:
            规范化后的 prompt 字符串
        """
        if not isinstance(prompt, str):
            prompt = str(prompt)
        
        # 替换常见的中文引号和标点符号为标准 ASCII 字符
        replacements = {
            '\u201c': '"',  # 左双引号 "
            '\u201d': '"',  # 右双引号 "
            '\u2018': "'",  # 左单引号 '
            '\u2019': "'",  # 右单引号 '
            '\u201a': "'",  # 单引号低位
            '\u201b': "'",  # 单引号高位
            '\u201e': '"',  # 双引号低位
            '\u201f': '"',  # 双引号高位
            '\u2013': '-',  # 短横线
            '\u2014': '--', # 长横线
            '\u2015': '--', # 水平条
            '\u2026': '...', # 省略号
            '\u00a0': ' ',  # 不间断空格
            '\u200b': '',   # 零宽空格（移除）
            '\u200c': '',   # 零宽非连字符（移除）
            '\u200d': '',   # 零宽连字符（移除）
            '\ufeff': '',   # 零宽无断空格（移除）
        }
        
        normalized = prompt
        # 先进行字符替换
        for old_char, new_char in replacements.items():
            normalized = normalized.replace(old_char, new_char)
        
        # 尝试编码为 ASCII 进行验证
        try:
            # 如果能够编码为 ASCII，直接返回
            normalized.encode('ascii', errors='strict')
            return normalized
        except UnicodeEncodeError:
            # 有非 ASCII 字符，需要进一步处理
            # 但保留中文字符，只清理特殊标点符号
            import re
            # 移除通用标点符号范围和补充标点符号
            normalized = re.sub(r'[\u2000-\u206F]', '', normalized)
            normalized = re.sub(r'[\u2E00-\u2E7F]', '', normalized)
            
            # 最终检查：确保可以编码为 UTF-8
            try:
                normalized.encode('utf-8')
            except UnicodeEncodeError:
                normalized = normalized.encode('utf-8', errors='replace').decode('utf-8', errors='replace')
            
            return normalized
    
    def __init__(self):
        """初始化 Gemini 客户端"""
        if not OPENAI_AVAILABLE:
            raise ImportError(
                "openai 库未安装。请运行: pip install openai 或 uv add openai"
            )
        
        self.config = get_config().get_gemini_config()
        api_key = self.config.get("api_key")
        
        if not api_key:
            raise ValueError("GEMINI_API_KEY 环境变量未设置")
        
        model_name = self.config.get("model", "gemini-3-pro-preview")
        self.model_name = model_name
        self.temperature = self.config.get("temperature", 0.7)
        self.max_tokens = self.config.get("max_tokens", 4096)
        
        # Gemini 3 的 thinking_level（推理深度）
        # 注意：即使使用 OpenAI 兼容 API，Gemini 3 仍然需要通过 extra_body 传递 thinking_level
        # 可选值：low, medium, high
        self.thinking_level = self.config.get("thinking_level", "high")
        
        # 获取 base_url（如果配置了 OpenAI 兼容的端点）
        # Google Gemini 3 的 OpenAI 兼容端点
        base_url = self.config.get("base_url")
        
        if not base_url:
            # Gemini 3 的 OpenAI 兼容端点（注意末尾有斜杠）
            base_url = "https://generativelanguage.googleapis.com/v1beta/openai/"
        
        # 初始化 OpenAI 客户端
        self.client = AsyncOpenAI(
            api_key=api_key,
            base_url=base_url,
        )
        
        logger.info(f"Gemini 3 客户端初始化成功（OpenAI 兼容 API）: {model_name}")
        logger.debug(f"Base URL: {base_url}, Thinking Level: {self.thinking_level}")
    
    async def generate(
        self,
        prompt: str,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> str:
        """
        生成文本
        
        Args:
            prompt: 提示词
            temperature: 温度参数
            max_tokens: 最大 token 数
        
        Returns:
            生成的文本
        """
        try:
            # 规范化 prompt
            prompt = self._normalize_prompt(prompt)
            
            temperature = temperature or self.temperature
            max_tokens = max_tokens or self.max_tokens
            
            # Gemini 3 的 thinking_level 通过 extra_body 传递（即使使用 OpenAI 兼容 API）
            # reasoning_effort 是 OpenAI 标准参数，但 Gemini 3 使用 thinking_level
            response = await self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": "user", "content": prompt}
                ],
                temperature=temperature,
                max_tokens=max_tokens,
                extra_body={"reasoning_effort": self.thinking_level},
            )
            
            return response.choices[0].message.content or ""
        except Exception as e:
            logger.error(f"文本生成失败: {e}")
            raise
    
    async def generate_with_vision(
        self,
        prompt: str,
        image_base64: str,
        temperature: Optional[float] = None,
    ) -> str:
        """
        使用视觉输入生成文本
        
        Args:
            prompt: 提示词
            image_base64: Base64 编码的图片
            temperature: 温度参数
        
        Returns:
            生成的文本
        """
        try:
            # 规范化 prompt
            prompt = self._normalize_prompt(prompt)
            
            temperature = temperature or self.temperature
            
            # 解码图片
            image_bytes = base64.b64decode(image_base64)
            
            # 准备消息内容（OpenAI 格式支持 base64 图片）
            messages = [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": prompt
                        },
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/png;base64,{image_base64}"
                            }
                        }
                    ]
                }
            ]
            
            # Gemini 3 的 thinking_level 通过 extra_body 传递（即使使用 OpenAI 兼容 API）
            response = await self.client.chat.completions.create(
                model=self.model_name,
                messages=messages,
                temperature=temperature,
                max_tokens=self.max_tokens,
                extra_body={"reasoning_effort": self.thinking_level},
            )
            
            return response.choices[0].message.content or ""
        except Exception as e:
            logger.error(f"视觉生成失败: {e}")
            raise
    
    async def generate_with_multiple_images(
        self,
        prompt: str,
        images_base64: List[str],
        temperature: Optional[float] = None,
    ) -> str:
        """
        使用多张图片生成文本
        
        Args:
            prompt: 提示词
            images_base64: Base64 编码的图片列表
            temperature: 温度参数
        
        Returns:
            生成的文本
        """
        try:
            # 规范化 prompt
            prompt = self._normalize_prompt(prompt)
            
            temperature = temperature or self.temperature
            
            # 构建消息内容
            content = [{"type": "text", "text": prompt}]
            
            for img_base64 in images_base64:
                content.append({
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/png;base64,{img_base64}"
                    }
                })
            
            messages = [
                {
                    "role": "user",
                    "content": content
                }
            ]
            
            # Gemini 3 的 thinking_level 通过 extra_body 传递（即使使用 OpenAI 兼容 API）
            response = await self.client.chat.completions.create(
                model=self.model_name,
                messages=messages,
                temperature=temperature,
                max_tokens=self.max_tokens,
                extra_body={"reasoning_effort": self.thinking_level},
            )
            
            return response.choices[0].message.content or ""
        except Exception as e:
            logger.error(f"多图生成失败: {e}")
            raise
