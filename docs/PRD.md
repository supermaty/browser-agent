这个项目的目的是做一个智能的Agent，能够根据用户自然语言指令，分析业务文档和网站使用指南，得出网站操作路径，再模拟真人在对应网站进行对应操作，最终下载目标数据。

整体可分为三大块（有必要你可以自己添加）：
1. 业务分析Agent
2. 网站操作Agent
3. 通用浏览器操作Agent

使用的技术栈包括打但不限于：
1. Langgraph框架搭建多Agent协作平台
2. 使用Open AI协议跟调用大模型（gemini3） 需要考虑open AI协议是否支持传图片给大模型识别
3. 使用Playwright MCP server 社区增强版


通用浏览器操作Agent具备的能力：
感知 (Input)： 接收用户指令（例如：“去小红书搜一下 2026 年的流行色”）。
决策 (Reasoning)： 将指令发给大模型（如 Gemini、Claude）。模型发现自己不会上网，于是从宿主提供的“工具清单”里找到了 playwright-server。
分发 (Dispatching)： 作为宿主的 Agent 根据模型的请求，调用对应的 MCP Server 工具。
执行 (Action)： MCP Server（Playwright）在浏览器里点击、输入。
反馈 (Observation)： 宿主将执行结果（网页截图或 HTML）返回给模型。
迭代 (Loop)： 模型判断是否完成。如果没有，继续下达下一个 MCP 调用指令。

要能够：
1. 自动转换 Schema
2. Stdio 通信
3. 状态反馈