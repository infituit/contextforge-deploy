# 客户端接入

先取得初始化返回的 virtual server ID，用客户端可达的 Gateway base URL 组合 `/servers/<id>/mcp/`。容器内部回连地址不能直接当成远程客户端地址。

OpenCode V2 项目级 `opencode.jsonc` 示例，只合并对应条目，不覆盖已有配置：

```jsonc
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "servers": {
      "contextforge": {
        "type": "remote",
        "url": "http://127.0.0.1:4444/servers/<server-id>/mcp/",
        "oauth": false,
        "headers": {
          "Authorization": "Bearer {file:~/.local/share/opencode/credentials/contextforge-token}",
        },
      },
    },
  },
}
```

在自己的私密编辑器保存 Token 文件（仅 Token，不含 Bearer 前缀），目录权限 0700、文件权限 0600。它是当前环境凭据，不随仓库分发。连接管理 MCP 的身份需要有权读取和使用该 server、执行其工具；初始化脚本创建资源不等于为其他身份授权。

```bash
opencode mcp list
```

如需强制刷新，OpenCode 使用 `/reload`。`connected` 后再列工具并调用 `contextforge-admin-health`，不能只验证 HTTP health。

参考：[OpenCode MCP 文档](https://opencode.ai/docs/mcp-servers)。其他客户端采用同一 Streamable HTTP endpoint 与 Bearer header，配置结构以客户端文档为准。
