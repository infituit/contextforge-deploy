---
name: contextforge-manage
description: 使用已连接的 ContextForge 管理 MCP 查询、注册或更新上游 MCP，创建或更新 virtual server、调整关联工具，并验证操作结果。适用于“添加 MCP”“分配工具”“管理 ContextForge”；不用于 Docker 部署、OpenCode 接入、账号角色治理或密钥轮换。
---

# ContextForge 操作参考

面向通过现有管理 MCP 操作 ContextForge 的 agent。先发现工具与目标资源，再执行用户要求的修改；不把常规操作扩大为部署、认证或权限改造。

## 工具发现与能力边界

- 优先使用已连接的 `contextforge` MCP，检索 `contextforge-admin-*` 的当前签名后调用。下文为该管理工具集的参考，不能替代运行时 schema。
- Code Mode 示例：先用 `search({namespace: "contextforge", query: "list-gateways"})` 获取完整调用表达式，再使用返回的 `tools.contextforge["contextforge-admin-list-gateways"](...)`。不同客户端以实际暴露名称为准。
- 不在 skill 中存放实例地址、Token、账号或资源 ID。从当前连接和用户任务确定目标；存在多个实例或同名资源时，先消除歧义。
- 当前工具集未提供删除、账号角色管理或任意 REST 请求能力。缺少能力时说明具体阻塞，不自行新建工具、切换 SSH/REST 绕过或修改权限。
- 用户已明确要求的创建和更新可以执行；额外变更另行确认。凭据只作为必要输入传递，不在结果、示例或日志中复述。

| 资源                | 当前工具后缀                                                       | 关键输入                   |
| ------------------- | ------------------------------------------------------------------ | -------------------------- |
| 健康                | `health`                                                           | 无参数                     |
| 上游 MCP（gateway） | `list-gateways`、`get-gateway`、`create-gateway`、`update-gateway` | 查询/更新使用 `gateway_id` |
| Virtual server      | `list-servers`、`get-server`、`create-server`、`update-server`     | 查询/更新使用 `server_id`  |
| 工具定义            | `list-tools`、`get-tool`                                           | 查询单项使用 `tool_id`     |

完整名称均以 `contextforge-admin-` 开头。Gateway 是注册进来的上游 MCP；virtual server 是组织工具后提供给客户端的出口；二者不是同一个资源。

## 查询、定位与完整性

1. 需要排查连接时调用 `health`；健康成功不等于上游可用或所有工具可调用。
2. 用对应 `list-*` 找候选，再用 `get-*` 确认 ID、名称和当前配置。更新使用 ID，不凭名称猜 ID。
3. 列表工具接受 `limit`（1–100）及 `cursor`。按实际响应中的游标继续取页；不要编造游标、页码或固定响应包装。
4. 当前连接实测列表可以直接返回数组，不保证有分页元数据。请求一个大 `limit` 不代表已获得全量；未提供继续分页依据时，注明结果范围，不把“当前列表未找到”当成全实例不存在。
5. 用结构化结果选取字段。若客户端返回 MCP `content[].text`，仅在其确为 JSON 时解析；不要把整个结果强制假定为同一种包装。
6. `associatedTools` 可以是工具名称，而 `associatedToolIds` 是 ID。关联更新必须从真实工具记录或 ID 字段获取 ID，不能把显示名称当 ID。

## 注册和更新上游 MCP

- 先查询是否已有相同目标，避免重复注册。相同名称但 URL 不同，不自动覆盖。
- 确定上游 MCP endpoint、transport 和必要认证输入。URL 必须从 ContextForge 所在运行环境可达；agent 能访问，不代表网关容器能访问。
- `create-gateway` 当前必填 `name`、`url`、`visibility: "private"`；`transport` 按实际上游选择 `STREAMABLEHTTP` 或 `SSE`，不要按 URL 后缀猜测。
- Bearer 上游认证使用当前 schema 的 `authType: "bearer"` 和 `authToken`。不要混淆“客户端连接管理 MCP 的 Token”与“ContextForge 调用上游的凭据”。
- `update-gateway` 传 `gateway_id` 和需要变动的字段；不将读取到的整个响应回传，不主动清空未要求修改的认证字段。
- schema 中没有的 OAuth 参数、多 header 或其他认证结构不自行补造；指出当前工具缺口。
- 写入后 `get-gateway` 核对目标，再 `list-tools`/`get-tool` 查看实际发现的工具。API 创建成功不代表上游握手和工具发现已成功。

无认证上游的调用形状（先检索当前签名；替换为用户提供的值）：

```javascript
await tools.contextforge["contextforge-admin-create-gateway"]({
  name: upstreamName,
  url: upstreamMcpUrl,
  transport: "STREAMABLEHTTP",
  authType: "none",
  visibility: "private",
});
```

## 创建 virtual server 与关联工具

当前 `create-server` 使用嵌套 `server`，而 `update-server` 使用平铺参数。不要混用 REST 字段名或为创建调用添加未暴露的字段。

```javascript
const created = await tools.contextforge["contextforge-admin-create-server"]({
  server: { name: serverName, visibility: "private" },
  visibility: "private",
});
```

- 从实际响应取得 server ID；当前创建工具未暴露关联工具参数，创建后使用 `update-server` 设置 `associatedTools`。
- 新 server 只关联用户选定的工具，不默认关联全部工具，也不默认包含管理工具。
- 对已有 server，先 `get-server` 取得现有关联 ID。把 `associatedTools` 视为完整目标集合，不假定调用会自动追加。
  - 添加：现有 ID 与新增 ID 合并去重。
  - 移除：只移除用户指定 ID，其余保留。
  - 替换或清空：仅在用户明确要求时提交完整替换集合或空数组。
- 提交前可用 `get-tool` 核对目标工具。提交后 `get-server` 对比实际关联 ID，避免同名工具误绑及无意丢失原关联。
- `instructions` 缺省表示不修改，`null` 表示清除，空字符串表示不发送 instructions；仅按用户意图设置。

```javascript
await tools.contextforge["contextforge-admin-update-server"]({
  server_id: targetServerId,
  associatedTools: desiredToolIds,
});
```

## 验证与故障定位

- 创建/更新后读回，核对本次修改字段；不只报告 HTTP 成功或无异常。
- 对客户端出口，核对 virtual server 的 MCP endpoint 与 `tools/list`。返回 URL 若含 localhost 或容器内部主机名，不直接认定外部客户端可达；结合当前连接的可达地址确认。
- 需要证明端到端可用时，调用一个已确认无副作用的上游工具。不要为验证自动执行写入、删除、收费或其他有外部效果的工具。
- 当前管理工具集不提供任意 virtual server 的握手和任意上游工具调用。没有相应客户端能力时，明确报告“配置已读回，端到端调用未验证”，不要声称全链路成功。
- 超时：区分 agent → 管理 MCP 与 ContextForge → 上游/内部 REST 的可达性。特别检查容器内 localhost 指向谁、宿主机回连是否可达；不直接关闭网络保护。
- 401/403：报告失败环节及所需权限或凭据，不自行轮换密钥、改角色或禁用认证。
- Schema 错误：重新发现当前工具签名，检查嵌套结构和字段大小写。远端可能已完成写入后才超时，重试创建前先查询，防止重复资源。
- 列表、单项查询及更新结果不一致时，读回确认后再决定下一步；不以重启整个服务代替定位。

## 交付结果

简要报告资源名称/ID、做了什么、读回与调用验证结果，以及必要的下一步。区分配置成功、工具发现成功和实际调用成功。不要输出凭据、无关账号信息或未经验证的全量结论。
