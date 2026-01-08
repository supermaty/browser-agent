.PHONY: install install-dev setup test clean run help

help: ## 显示帮助信息
	@echo "可用的命令:"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2}'

install: ## 使用 uv 安装依赖
	uv sync --no-dev

install-dev: ## 安装开发依赖
	uv sync

setup: install ## 完整设置（安装依赖 + Playwright）
	uv run playwright install chromium
	@echo "设置完成！"

test: ## 运行测试
	uv run pytest tests/

run: ## 启动开发服务器
	uv run uvicorn main:app --reload --host 0.0.0.0 --port 8000

clean: ## 清理缓存和临时文件
	find . -type d -name __pycache__ -exec rm -r {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	rm -rf .pytest_cache .coverage htmlcov
