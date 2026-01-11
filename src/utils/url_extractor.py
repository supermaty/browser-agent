"""URL 提取和推断模块"""

import re
from typing import Optional, Dict, List, TYPE_CHECKING

if TYPE_CHECKING:
    from ..llm.gemini_client import GeminiClient

from ..utils.logger import setup_logger

logger = setup_logger(__name__)


class URLExtractor:
    """URL 提取和推断器"""
    
    # 常用网站映射表（中文网站名称到 URL 的映射）
    WEBSITE_MAP = {
        # 搜索引擎
        "百度": "https://www.baidu.com",
        "baidu": "https://www.baidu.com",
        "google": "https://www.google.com",
        "谷歌": "https://www.google.com",
        "bing": "https://www.bing.com",
        "必应": "https://www.bing.com",
        
        # 社交和内容平台
        "小书": "https://www.xiaohongshu.com",
        "小红书": "https://www.xiaohongshu.com",
        "微信": "https://weixin.qq.com",
        "wechat": "https://weixin.qq.com",
        "微博": "https://weibo.com",
        "weibo": "https://weibo.com",
        "知乎": "https://www.zhihu.com",
        "zhihu": "https://www.zhihu.com",
        "豆瓣": "https://www.douban.com",
        "douban": "https://www.douban.com",
        "抖音": "https://www.douyin.com",
        "bilibili": "https://www.bilibili.com",
        "哔哩哔哩": "https://www.bilibili.com",
        
        # 电商平台
        "淘宝": "https://www.taobao.com",
        "taobao": "https://www.taobao.com",
        "天猫": "https://www.tmall.com",
        "tmall": "https://www.tmall.com",
        "京东": "https://www.jd.com",
        "jd": "https://www.jd.com",
        "拼多多": "https://www.pinduoduo.com",
        
        # 其他常用网站
        "github": "https://github.com",
        "stackoverflow": "https://stackoverflow.com",
        "youtube": "https://www.youtube.com",
        "facebook": "https://www.facebook.com",
        "twitter": "https://twitter.com",
        "instagram": "https://www.instagram.com",
    }
    
    def __init__(self, gemini_client: Optional["GeminiClient"] = None):
        """
        初始化 URL 提取器
        
        Args:
            gemini_client: Gemini 客户端实例（可选，用于 LLM 推断）
        """
        self.gemini_client = gemini_client
    
    def extract_url_from_task(self, task: str) -> Optional[str]:
        """
        从任务描述中提取或推断 URL
        
        Args:
            task: 任务描述
        
        Returns:
            提取的 URL，如果无法提取则返回 None
        """
        # 方法 1: 直接提取 URL
        url = self._extract_direct_url(task)
        if url:
            logger.info(f"直接提取到 URL: {url}")
            return url
        
        # 方法 2: 从网站映射表中查找
        url = self._extract_from_website_map(task)
        if url:
            logger.info(f"从网站映射表找到 URL: {url}")
            return url
        
            # 方法 3: 使用 LLM 推断 URL（异步）
            # 注意：这需要在异步上下文中调用
            # url = await self._infer_url_with_llm(task)
            # if url:
            #     logger.info(f"使用 LLM 推断出 URL: {url}")
            #     return url
        
        logger.warning(f"无法从任务中提取 URL: {task}")
        return None
    
    def _extract_direct_url(self, text: str) -> Optional[str]:
        """
        直接提取文本中的 URL
        
        Args:
            text: 文本内容
        
        Returns:
            提取的 URL 或 None
        """
        # URL 正则表达式
        url_pattern = r'https?://[^\s<>"{}|\\^`\[\]]+[^\s<>"{}|\\^`\[\].,;:!?]'
        urls = re.findall(url_pattern, text)
        
        if urls:
            # 返回第一个找到的 URL
            url = urls[0]
            # 清理尾部的标点符号
            url = url.rstrip('.,;:!?')
            return url
        
        # 也尝试提取不带协议的 URL（如 www.example.com）
        domain_pattern = r'\b(?:www\.)?[a-zA-Z0-9][a-zA-Z0-9-]{0,61}[a-zA-Z0-9]?\.[a-zA-Z]{2,}(?:/[^\s]*)?\b'
        domains = re.findall(domain_pattern, text)
        
        if domains:
            domain = domains[0]
            # 如果没有协议，添加 https://
            if not domain.startswith(('http://', 'https://')):
                domain = 'https://' + domain
            return domain
        
        return None
    
    def _extract_from_website_map(self, text: str) -> Optional[str]:
        """
        从网站映射表中查找 URL
        
        Args:
            text: 文本内容
        
        Returns:
            找到的 URL 或 None
        """
        text_lower = text.lower()
        
        # 查找映射表中的关键词
        for keyword, url in self.WEBSITE_MAP.items():
            if keyword.lower() in text_lower:
                # 检查是否已经有 URL（避免重复）
                if not self._extract_direct_url(text):
                    return url
        
        return None
    
    async def _infer_url_with_llm(self, task: str) -> Optional[str]:
        """
        使用 LLM 推断 URL
        
        Args:
            task: 任务描述
        
        Returns:
            推断的 URL 或 None
        """
        # 延迟导入避免循环依赖
        if self.gemini_client is None:
            logger.warning("GeminiClient 未初始化，无法使用 LLM 推断 URL")
            return None
        
        prompt = f"""分析以下任务描述，推断需要访问的网站 URL。

        任务：{task}

        请根据任务意图，推断出最可能的网站 URL。如果任务中提到具体的网站名称，请返回对应的 URL。

        可参考的常用网站：
        {self._format_website_map()}

        请只返回 URL（如果有），格式如下：
        - 如果有明确的 URL，直接返回 URL
        - 如果是常用网站，返回对应的 URL
        - 如果无法确定，返回 "UNKNOWN"

        只返回 URL，不要其他解释。"""

        try:
            response = await self.gemini_client.generate(prompt)
            response = response.strip()
            
            # 清理响应（移除可能的引号、换行等）
            response = response.strip('"\'`\n')
            
            # 检查是否是有效的 URL
            if response and response != "UNKNOWN" and response.upper() != "NONE":
                # 验证是否是 URL
                if re.match(r'https?://', response):
                    return response
                # 如果是域名，添加协议
                elif re.match(r'^[a-zA-Z0-9][a-zA-Z0-9-]{0,61}[a-zA-Z0-9]?\.[a-zA-Z]{2,}', response):
                    return 'https://' + response
            
            return None
        except Exception as e:
            logger.error(f"LLM 推断 URL 失败: {e}")
            return None
    
    def _format_website_map(self) -> str:
        """格式化网站映射表为字符串"""
        formatted = []
        for keyword, url in sorted(self.WEBSITE_MAP.items(), key=lambda x: x[0]):
            formatted.append(f"- {keyword}: {url}")
        return "\n".join(formatted[:20])  # 限制数量
    
    def add_website_mapping(self, keyword: str, url: str) -> None:
        """
        添加网站映射
        
        Args:
            keyword: 关键词
            url: 对应的 URL
        """
        self.WEBSITE_MAP[keyword.lower()] = url
        logger.info(f"添加网站映射: {keyword} -> {url}")
    
    def get_website_map(self) -> Dict[str, str]:
        """获取网站映射表"""
        return self.WEBSITE_MAP.copy()
