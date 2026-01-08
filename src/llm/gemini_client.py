"""Gemini 3 客户端封装 - 使用新的 google.genai API"""

import base64
from typing import Optional, Dict, Any, List
import warnings

# 优先使用新的 google.genai API
try:
    import google.genai as genai
    USE_NEW_API = True
    logger_msg = "使用新的 google.genai API"
except ImportError:
    # 如果新 API 不可用，回退到旧的 API 并抑制警告
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=FutureWarning)
        import google.generativeai as genai
    USE_NEW_API = False
    logger_msg = "使用旧的 google.generativeai API（已弃用）"

from ..utils.logger import setup_logger
from ..utils.config import get_config

logger = setup_logger(__name__)


class GeminiClient:
    """Gemini 3 客户端"""
    
    def __init__(self):
        """初始化 Gemini 客户端"""
        self.config = get_config().get_gemini_config()
        api_key = self.config.get("api_key")
        
        if not api_key:
            raise ValueError("GEMINI_API_KEY 环境变量未设置")
        
        model_name = self.config.get("model", "gemini-1.5-pro")
        self.temperature = self.config.get("temperature", 0.7)
        self.max_tokens = self.config.get("max_tokens", 4096)
        
        # 使用实例变量跟踪使用的 API 版本
        self.use_new_api = USE_NEW_API
        
        # 根据 API 版本使用不同的初始化方式
        if USE_NEW_API:
            # 新的 google.genai API
            try:
                # 新 API 可能使用 Client 类或其他方式
                # 尝试多种常见的初始化方式
                if hasattr(genai, 'Client'):
                    self.client = genai.Client(api_key=api_key)
                    self.model_name = model_name
                    logger.info(f"Gemini 客户端初始化成功（新 API - Client）: {model_name}")
                elif hasattr(genai, 'configure'):
                    # 如果新 API 也有 configure 方法
                    genai.configure(api_key=api_key)
                    if hasattr(genai, 'GenerativeModel'):
                        self.model = genai.GenerativeModel(model_name)
                        logger.info(f"Gemini 客户端初始化成功（新 API - GenerativeModel）: {model_name}")
                    else:
                        raise AttributeError("新 API 中没有 GenerativeModel")
                else:
                    raise AttributeError("无法找到新 API 的初始化方法")
            except Exception as e:
                # 如果新 API 初始化失败，回退到旧 API
                logger.warning(f"新 API 初始化失败: {e}，回退到旧 API")
                self.use_new_api = False
                try:
                    import google.generativeai as genai_old
                    genai_old.configure(api_key=api_key)
                    self.model = genai_old.GenerativeModel(model_name)
                    logger.info(f"Gemini 客户端初始化成功（旧 API 回退）: {model_name}")
                except Exception as e2:
                    logger.error(f"旧 API 回退也失败: {e2}")
                    raise
        else:
            # 旧的 google.generativeai API
            genai.configure(api_key=api_key)
            self.model = genai.GenerativeModel(model_name)
            logger.info(f"Gemini 客户端初始化成功（旧 API）: {model_name}")
    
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
            temperature = temperature or self.temperature
            max_tokens = max_tokens or self.max_tokens
            
            if self.use_new_api:
                # 新 API 调用方式
                response = await self._generate_new_api(prompt, temperature, max_tokens)
                return response
            else:
                # 旧 API 调用方式
                generation_config = {
                    "temperature": temperature,
                    "max_output_tokens": max_tokens,
                }
                response = await self._async_generate(prompt, generation_config)
                return response.text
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
            # 解码图片
            image_bytes = base64.b64decode(image_base64)
            
            # 准备内容
            import PIL.Image
            from io import BytesIO
            
            image = PIL.Image.open(BytesIO(image_bytes))
            temperature = temperature or self.temperature
            
            if self.use_new_api:
                # 新 API 调用方式
                response = await self._generate_with_vision_new_api(prompt, image, temperature)
                return response
            else:
                # 旧 API 调用方式
                generation_config = {
                    "temperature": temperature,
                    "max_output_tokens": self.max_tokens,
                }
                response = await self._async_generate_content_with_image(
                    prompt,
                    image,
                    generation_config
                )
                return response.text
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
            import PIL.Image
            from io import BytesIO
            
            images = []
            for img_base64 in images_base64:
                image_bytes = base64.b64decode(img_base64)
                image = PIL.Image.open(BytesIO(image_bytes))
                images.append(image)
            
            temperature = temperature or self.temperature
            
            if self.use_new_api:
                # 新 API 调用方式
                response = await self._generate_with_multiple_images_new_api(prompt, images, temperature)
                return response
            else:
                # 旧 API 调用方式
                generation_config = {
                    "temperature": temperature,
                    "max_output_tokens": self.max_tokens,
                }
                content = [prompt] + images
                response = await self._async_generate_content(content, generation_config)
                return response.text
        except Exception as e:
            logger.error(f"多图生成失败: {e}")
            raise
    
    async def _generate_new_api(
        self,
        prompt: str,
        temperature: float,
        max_tokens: int,
    ) -> str:
        """使用新 API 生成文本"""
        import asyncio
        loop = asyncio.get_event_loop()
        
        def _sync_generate():
            try:
                # 尝试多种可能的调用方式
                # 方式1: 如果 client 有 generate_content 方法
                if hasattr(self.client, 'generate_content'):
                    response = self.client.generate_content(
                        model=self.model_name,
                        contents=prompt,
                        temperature=temperature,
                        max_output_tokens=max_tokens,
                    )
                    return self._extract_text_from_response(response)
                
                # 方式2: 如果 client.models 存在
                if hasattr(self.client, 'models'):
                    response = self.client.models.generate_content(
                        model=self.model_name,
                        contents=prompt,
                        config={
                            "temperature": temperature,
                            "max_output_tokens": max_tokens,
                        }
                    )
                    return self._extract_text_from_response(response)
                
                # 方式3: 直接调用 client
                response = self.client(
                    prompt,
                    model=self.model_name,
                    temperature=temperature,
                    max_tokens=max_tokens,
                )
                return self._extract_text_from_response(response)
                
            except Exception as e:
                logger.error(f"新 API 调用失败: {e}")
                raise
        
        return await loop.run_in_executor(None, _sync_generate)
    
    def _extract_text_from_response(self, response) -> str:
        """从响应中提取文本"""
        if hasattr(response, 'text'):
            return response.text
        elif hasattr(response, 'content'):
            if isinstance(response.content, str):
                return response.content
            elif hasattr(response.content, 'text'):
                return response.content.text
        elif isinstance(response, str):
            return response
        else:
            return str(response)
    
    async def _generate_with_vision_new_api(
        self,
        prompt: str,
        image: Any,
        temperature: float,
    ) -> str:
        """使用新 API 生成文本（带图片）"""
        import asyncio
        loop = asyncio.get_event_loop()
        
        def _sync_generate():
            try:
                content = [prompt, image]
                # 尝试多种调用方式
                if hasattr(self.client, 'generate_content'):
                    response = self.client.generate_content(
                        model=self.model_name,
                        contents=content,
                        temperature=temperature,
                        max_output_tokens=self.max_tokens,
                    )
                    return self._extract_text_from_response(response)
                elif hasattr(self.client, 'models'):
                    response = self.client.models.generate_content(
                        model=self.model_name,
                        contents=content,
                        config={
                            "temperature": temperature,
                            "max_output_tokens": self.max_tokens,
                        }
                    )
                    return self._extract_text_from_response(response)
                else:
                    response = self.client(content, model=self.model_name, temperature=temperature)
                    return self._extract_text_from_response(response)
            except Exception as e:
                logger.error(f"新 API 视觉调用失败: {e}")
                raise
        
        return await loop.run_in_executor(None, _sync_generate)
    
    async def _generate_with_multiple_images_new_api(
        self,
        prompt: str,
        images: List[Any],
        temperature: float,
    ) -> str:
        """使用新 API 生成文本（多图）"""
        import asyncio
        loop = asyncio.get_event_loop()
        
        def _sync_generate():
            try:
                content = [prompt] + images
                # 尝试多种调用方式
                if hasattr(self.client, 'generate_content'):
                    response = self.client.generate_content(
                        model=self.model_name,
                        contents=content,
                        temperature=temperature,
                        max_output_tokens=self.max_tokens,
                    )
                    return self._extract_text_from_response(response)
                elif hasattr(self.client, 'models'):
                    response = self.client.models.generate_content(
                        model=self.model_name,
                        contents=content,
                        config={
                            "temperature": temperature,
                            "max_output_tokens": self.max_tokens,
                        }
                    )
                    return self._extract_text_from_response(response)
                else:
                    response = self.client(content, model=self.model_name, temperature=temperature)
                    return self._extract_text_from_response(response)
            except Exception as e:
                logger.error(f"新 API 多图调用失败: {e}")
                raise
        
        return await loop.run_in_executor(None, _sync_generate)
    
    async def _async_generate(
        self,
        prompt: str,
        generation_config: Dict[str, Any],
    ):
        """异步生成文本（同步API的异步包装）- 旧 API"""
        import asyncio
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            lambda: self.model.generate_content(
                prompt,
                generation_config=generation_config,
            )
        )
    
    async def _async_generate_content(
        self,
        content: List,
        generation_config: Dict[str, Any],
    ):
        """异步生成内容（同步API的异步包装）- 旧 API"""
        import asyncio
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            lambda: self.model.generate_content(
                content,
                generation_config=generation_config,
            )
        )
    
    async def _async_generate_content_with_image(
        self,
        prompt: str,
        image: Any,
        generation_config: Dict[str, Any],
    ):
        """异步生成内容（带图片）- 旧 API"""
        import asyncio
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            lambda: self.model.generate_content(
                [prompt, image],
                generation_config=generation_config,
            )
        )
