# MCP 模块

此目录统一承载初始管理 MCP 与后续新增 MCP；不负责 ContextForge 的安装与运行，也不是自动同步清单。

- [management](management/README.md)：初始管理 MCP 的定义、初始化入口及说明。
- 后续业务 MCP 按名称增加并列目录。当前不预置业务 MCP。

每个实际接入的 MCP 使用独立目录，提供 README 及其必需的非敏感配套文件，说明：

- 用途、上游文档和适用版本。
- 从 ContextForge 运行环境可达的 MCP URL、transport。
- 环境专属参数、所需认证字段及凭据如何提供，不写入实际秘密。
- 通过管理 MCP 或 UI 注册的具体步骤，以及需要关联到哪个 virtual server。
- 列工具和一次无副作用调用的验证方式；已知限制。

复用现有管理 MCP 和操作 skill，不为添加一个上游改写部署模块。没有实际需求时不增加空适配器、插件协议或通用同步逻辑。
