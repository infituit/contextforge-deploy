|IMPORTANT: Prefer retrieval-led reasoning over pre-training-led reasoning
|Scope:repo-root
|Format:pipe-index|keep concise|no prose/code blocks|preserve decision-changing constraints and evidence
|Overview:contextforge-deploy=快速部署可用 ContextForge + 初始管理 MCP + 操作 skill|多环境复用版本化内容，各环境独立提供参数与运行数据
|Boundary:围绕 ContextForge 部署与实际 MCP 接入扩展|ban:{通用部署平台,配置治理系统,隐式全量同步,从多环境要求推导环境编排}
|Where to look:使用入口与模块导航:README.md|边界与解释链路:docs/design.md|客户端接入:docs/client.md
|Where to look:安装方式:install/README.md|Docker Compose:install/docker-compose/{README.md,compose.yaml,env.example,install.py}
|Where to look:MCP 总入口:mcp/README.md|初始管理 MCP:mcp/management/{README.md,definitions.v1.json,bootstrap.py}|后续 MCP:mcp/<name>/
|Where to look:操作 skill:skills/contextforge-manage/SKILL.md|统一入口:starter.py|验证:tests/{test_install.py,test_management_mcp.py,test_repository.py}
|Responsibility:install/docker-compose=环境准备与服务运行|mcp/<name>=该 MCP 的定义、初始化或接入|skills=agent 操作流程|入口=组合/转发|ban:{安装逻辑注册MCP,MCP模块管理Docker,入口复制模块业务逻辑}
|Modularity:每个模块明确输入/输出/副作用/验证，可独立理解与使用|新增 MCP 优先在 mcp/<name>/ 局部增加内容，不改写安装模块|不为未发生需求预建适配器或插件框架
|Convenience:可靠的重复操作优先便利化，能一键则一键|快捷入口与逐步指引互补|ban:{强求全部一键,无理由退回全手工,隐藏必要输入与副作用}
|Encapsulation:对外屏蔽合理范围内的复杂性，内部保留完整解释链路|anchor:{starter.py,模块脚本,模块README,docs/design.md}|require:入口→模块→配置/默认值→命令/API→资源/数据影响→验证/失败处理|更新行为时同步对应解释
|Consistency:变更前检查适用 AGENTS 与可比实现；按相同职责/语义/约束比较结构、命名、输入、错误与验证|遵循全局一致性与偏离授权规则|必要偏离先说明障碍、最小调整和影响并获批准；不顺带迁移无关内容
|Abstraction:只抽取当前需求中的真实重复与稳定职责|先复用所属模块的现有路径；简单性不能以职责泄漏换取|ban:{假想扩展配置层,通用DSL,重复实现,为减少行数隐藏语义}
|Multi-environment:模板/定义可共用；地址/端口/身份/Token/加密密钥/数据/资源ID环境独立|同机实例区分运行目录/project/端口|ban:{提交真实凭据,硬编码现网地址或ID,复制现网秘密作模板}
|Initialization:anchor:{install/docker-compose/install.py,mcp/management/bootstrap.py}|重跑不覆盖已有环境、不重建加密密钥、不重复创建资源；冲突明确停止，不自动接管|不默认删除未声明资源或覆盖 UI/MCP 修改|仓库文件变更不等于授权操作运行实例
|Operational boundary:宿主机代理/Docker重启/虚拟机CPU/认证角色改造/数据清空不因部署目标自动获授权|必要时报告具体阻塞与影响，确认后只执行授权范围；继续独立工作
|Execution:目标与边界确认后主动完成实现、说明与验证，不逐步等催|可检索事实自行核实；只询问实质影响范围/接口/数据/安全边界的未决选择|用户例子不自动成为架构约定|机械迁移不扩展功能
|Information ownership:AGENTS=项目决策约束与检索索引|README=使用入口|模块README=参数/步骤/影响/故障处理|docs=详细设计解释|skill=可复用agent流程|禁止把临时进度或反思记录写入长期指引
|Verification:版本相关 API/schema 以实际契约为准，不凭记忆编造|mock 必须保护真实行为与契约，不仅复刻实现|路径变更检查入口/导入/文件定位/文档链接；Compose 变更做 config 校验且不输出展开秘密
|Validation levels:配置校验≠API读回≠MCP工具发现≠实际调用≠新环境端到端部署|按实际证据交付结果和关键限制；不擅自修改现有实例来验证
|Commands:离线测试=python3 -m unittest discover -s tests -v|安装帮助=python3 starter.py install --help|管理初始化帮助=python3 starter.py admin --help
