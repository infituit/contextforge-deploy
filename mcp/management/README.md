# Management MCP（可选）

面向需要用 MCP 管理自己 ContextForge 实例的维护者。这个模块用 Python 标准库将固定的 11 个 REST-backed 管理工具注册到一个 private virtual server；不是独立 MCP 服务，也不是通用同步框架。定义固定于 ContextForge **v1.1.1**，保存在 `definitions.v1.json`；不同环境独立运行，ID 由各自数据库生成，不复制账号、Token 或资源 ID。

## 显式初始化

先部署主 stack。网关必须允许内部 loopback 请求（Compose 的 `SSRF_ALLOW_LOCALHOST=true`）；此开关放宽 SSRF 防护，应保持网关仅本机可达，不向不可信调用者开放管理能力。工具的目标始终为**网关容器自己的** `http://127.0.0.1:4444`，与 bootstrap 使用的宿主机/隧道入口分开。

在私密编辑器中，将有相应 REST 管理权限的 Token 保存到运行目录之外的文件，只有 Token，不带 `Bearer `。文件应为 `0600` 或更严格，不能提交仓库。Token 的身份与 scope 必须允许 tools/servers 的读取和创建、servers 更新，以及随后工具会调用的 gateways/servers/tools 操作；模块不签发 Token、不变更角色或团队。

从仓库根目录：

```bash
python3 starter.py admin --help
chmod 600 "$HOME/.local/share/contextforge/management-token"
CONTEXTFORGE_TOKEN_FILE="$HOME/.local/share/contextforge/management-token" \
  python3 starter.py admin
```

直接调用等价入口：

```bash
CONTEXTFORGE_URL=http://127.0.0.1:4444 \
CONTEXTFORGE_TOKEN_FILE="$HOME/.local/share/contextforge/management-token" \
  python3 mcp/management/bootstrap.py
```

`CONTEXTFORGE_URL` 缺省为 `http://127.0.0.1:4444`，只接受不带路径、凭据、query 或 fragment 的 HTTP(S) origin。远程入口默认要求 HTTPS，或先建立本地 SSH 隧道。仅当你明确接受可信 LAN 上明文传输管理 Token 的风险时，附加 `--allow-http`；默认不会放行非 loopback HTTP。重定向始终被拒绝，避免凭据转发。需要明确指定已有团队时，可设置 `CONTEXTFORGE_TEAM_ID`；它作为创建 body 的同级字段传入，仍保持 private。不要把团队 ID 写入版本化定义。

运行会写入目标实例：先完整分页读取已有工具与 server，按精确名称查找并读回；有同名重复或配置冲突就停止。只创建缺失工具，创建 `contextforge-admin` server 时在嵌套 `associated_tools` 中一次绑定本次取得的真实工具 ID；v1.1.1 在同一数据库提交前完成关联，避免创建空 server 后更新失败的中间状态。成功只打印 MCP endpoint 与核验范围，不打印 Token 或原始响应。

## 调用链与 API 映射

```text
维护者 → bootstrap → ContextForge REST（创建管理工具与 virtual server）
MCP 客户端 → /servers/<本环境 ID>/mcp/ → REST-backed 工具
           → 容器内 ContextForge REST（使用工具保存的管理 Token）
           → gateway / server / tool 资源
```

客户端从 bootstrap 输出取得本环境 MCP 地址，配置自己获准使用此管理 virtual server 的调用 Token；客户端 Token 与工具内部保存的管理 Token 是不同职责。**能调用管理工具的客户端实际拥有这些工具背后的管理能力**，即使它不知道内部 Token；不要分配给普通业务客户端。

| 工具（均有 `contextforge-admin-` 前缀） | 内部 REST                    | 输入形状                                                                |
| --------------------------------------- | ---------------------------- | ----------------------------------------------------------------------- |
| `health`                                | `GET /health`                | 无参数                                                                  |
| `list-gateways`                         | `GET /gateways`              | 可选 `limit`、`cursor`                                                  |
| `get-gateway`                           | `GET /gateways/{gateway_id}` | `gateway_id`                                                            |
| `create-gateway`                        | `POST /gateways`             | 平铺 `name`、`url`、`visibility: private`，及可选 transport/auth 字段   |
| `update-gateway`                        | `PUT /gateways/{gateway_id}` | `gateway_id` + 要修改的字段                                             |
| `list-servers`                          | `GET /servers`               | 可选 `limit`、`cursor`                                                  |
| `get-server`                            | `GET /servers/{server_id}`   | `server_id`                                                             |
| `create-server`                         | `POST /servers`              | `server: {name, visibility: private, ...}` + 同级 `visibility: private` |
| `update-server`                         | `PUT /servers/{server_id}`   | `server_id` + 平铺字段；`associatedTools` 为完整目标 ID 集合            |
| `list-tools`                            | `GET /tools`                 | 可选 `limit`、`cursor`                                                  |
| `get-tool`                              | `GET /tools/{tool_id}`       | `tool_id`                                                               |

ContextForge 的 REST adapter 将 URL 模板参数从输入移入路径；GET 剩余参数作为 query，POST/PUT 剩余参数作为 JSON body。管理工具 schema 使用当前 MCP 字段（例如 `authType`、`authToken`、`associatedTools`），不要套用 bootstrap 的 snake_case 注册字段。

Bootstrap 自身使用的注册 API：

- `POST /tools`：`{tool: {name, url, integration_type: "REST", request_type, input_schema, auth_type: "bearer", auth_token, visibility: "private", ...}, team_id?}`。
- `POST /servers`：`{server: {name, visibility: "private", associated_tools: [真实工具 ID, ...], ...}, visibility: "private", team_id?}`，随后 GET 读回 `associatedToolIds`。此注册能力不扩展对客户端暴露的 `create-server` 工具 schema；管理 MCP 仍使用上表中的创建再更新流程。
- `PUT /servers/{id}` 的更新形状为 `{associatedTools: [真实工具 ID, ...]}`；bootstrap 本身不调用更新接口。
- 查重列表使用 `include_pagination=true&include_inactive=true&limit=100`，按 `nextCursor` 读取完毕；缺少分页元数据就停止，不将不完整列表当作不存在。

## 重跑、安全与边界

- 相同配置重跑仅 GET，不更新工具或 server。已有资源的可见配置、启用状态、关联 ID 或会改变调用行为的额外字段不同则拒绝复用；不会自动覆盖、迁移、删除或做全量同步。工具名称不提供命名空间隔离；同一实例同名冲突需维护者手工处理。
- REST 读取对已保存凭据做遮罩。bootstrap 只能核对 bearer 类型和公开配置，**不能证明内部保存的 Token 与本次文件内容一致**。重跑不会轮换凭据；替换本机文件也不会更新已注册工具。
- 创建时，同一个管理 Token 同时用于 bootstrap REST 鉴权和 11 个工具的内部 bearer 认证。内部副本同样会到期或被撤销。到期后工具调用可能 401/403；通过受控管理界面逐个更新内部凭据，再验证，不要用重跑代替轮换。
- 多个工具与 server 之间没有跨请求事务、自动回滚、并发锁或自动重试；单次 server 创建与其关联由服务端一起提交。网络超时可能发生在服务已写入之后；先查目标再重跑。仅部分工具已创建且 server 尚不存在时可以续跑；同名空 server 或非预期关联仍视为冲突，不会接管现有资源。
- 不创建上游 MCP、账号、角色或团队，不提供删除、凭据导出或任意 REST 请求工具。private 是资源可见性，不替代权限与团队检查。
- 配置读回不等于端到端 MCP 验证。维护者应在客户端执行 `initialize`、`tools/list`，确认只有这 11 个管理工具，再调用无副作用的 `health`。客户端入口可达不代表容器内部调用成功，健康成功也不证明所有上游可用。
- 管理 API 的工具详情、MCP 输入与日志可能包含调用时提交的上游凭据；按秘密保管，不把原始管理响应交给无关客户端。模块自身不打印响应 body，HTTP 错误仅报告状态码。

## 离线测试

```bash
python3 -m unittest discover -s tests -p 'test_management_mcp.py' -v
```

测试 mock 标准库 HTTP opener，不连接实例、不读取真实凭据。覆盖嵌套创建、真实 ID 绑定、读回、分页、冲突停止、部分创建续跑、无写入重跑、Token 文件限制和错误脱敏。API 结构参考 [v1.1.1 main.py](https://github.com/IBM/mcp-context-forge/blob/v1.1.1/mcpgateway/main.py)、[schemas.py](https://github.com/IBM/mcp-context-forge/blob/v1.1.1/mcpgateway/schemas.py) 与 [REST adapter](https://github.com/IBM/mcp-context-forge/blob/v1.1.1/mcpgateway/services/tool_service.py)。
