# 安装 ContextForge

- [Docker Compose](docker-compose/README.md)：运行 Gateway、Web UI 与 Redis，包含模板、环境准备与启动脚本。

统一入口 `python3 starter.py install ...` 当前调用 Docker Compose 安装模块。模块也可独立执行，不依赖管理 MCP 初始化。
