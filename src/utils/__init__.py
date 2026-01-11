"""工具类模块"""
# 延迟导入以避免循环导入
__all__ = ["URLExtractor"]

def __getattr__(name):
    """延迟导入"""
    if name == "URLExtractor":
        from .url_extractor import URLExtractor
        return URLExtractor
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")