# ContextForge Deploy

快速搭建一套可用的 ContextForge，初始化管理 MCP，并让 agent 使用配套 skill 进行日常操作。

本仓库提供有解释链路的快捷入口，不承担通用部署编排、自动配置同步、账号权限治理或宿主机维护。运行环境独立保存参数和秘密，不绑定某台服务器。

## 三个独立模块

| 模块         | 责任                                                               | 入口与说明                                                 |
| ------------ | ------------------------------------------------------------------ | ---------------------------------------------------------- |
| 部署         | 运行 Gateway、Web UI、Redis                                        | [install](install/README.md)                               |
| 初始管理 MCP | 在已运行的 ContextForge 注册 REST-backed 管理工具与 virtual server | [mcp/management](mcp/management/README.md)                 |
| 操作 skill   | 指导 agent 查询和配置 MCP、virtual server 及关联工具               | [contextforge-manage](skills/contextforge-manage/SKILL.md) |

`starter.py` 只负责转发到部署或初始化模块。模块可单独使用；已有 ContextForge 时不必使用本仓库部署。

## 快速开始

### 1. 准备并启动

在将要运行服务的机器，使用 Docker Compose v2 和 Python 3.9+：

```bash
python3 starter.py install prepare \
  --dir ~/docker-compose/contextforge --email admin@example.com
# 用私密编辑器检查运行目录 .env，按需要修改监听地址和端口。
python3 starter.py install up --dir ~/docker-compose/contextforge
```

默认仅监听本机。Web UI：`http://127.0.0.1:3001/app/login`；Gateway：`http://127.0.0.1:4444`。初始密码见运行目录的私密 `.env`，不要粘贴进对话或提交到 Git。首次生成后保留密钥，不重复初始化。

### 2. 初始化管理 MCP

登录 Web UI，创建用于本次管理操作的 API Token，将其存入本机私密文件。管理模块需要能够创建/读取工具及创建/更新 virtual server 的 API 身份；不由部署模块自动获取登录凭据或签发 Token。

将 Token 文件设为权限 0600，然后显式初始化：

```bash
CONTEXTFORGE_URL=http://127.0.0.1:4444 \
CONTEXTFORGE_TOKEN_FILE="$HOME/.local/share/contextforge/admin.token" \
python3 starter.py admin
```

详细参数与失败处理见 [管理 MCP 初始化](mcp/management/README.md)。bootstrap 输出当前实例生成的 MCP URL。客户端调用凭据和管理工具内部调用 REST 的凭据是两处使用；撤销后需要相应替换。

### 3. 接入 agent 与 skill

把生成的 virtual server MCP URL 和调用 Token 配置到客户端。OpenCode 示例见 [客户端接入](docs/client.md)。安装 skill：

```bash
mkdir -p ~/.agents/skills
# 如已安装同名 skill，请先比较，不要直接覆盖。
cp -R skills/contextforge-manage ~/.agents/skills/
```

确认客户端能列出管理工具并调用 `contextforge-admin-health`，再让 agent 使用 `contextforge-manage` 添加实际上游 MCP。

## 多环境与扩展

- 每个环境执行相同流程，独立填写参数、生成密钥和数据库 ID；不复制生产数据库或 Token 作为初始化模板。
- 同机多个实例使用不同 Compose project、端口和运行目录，详见部署模块。
- 后续 MCP 接入资料放在 [mcp](mcp/README.md)，按实际接入增加文件，不需要修改部署模块，也不引入通用同步框架。
- 日常用 MCP 或 UI 修改运行配置；本仓库不会在后台回写、覆盖或删除资源。

## 理解与验证

解释链路：`starter.py` → 模块脚本 → 版本化配置/定义 → Docker Compose 或管理 REST API → 运行资源 → 健康检查与读回。模块 README 列出参数、执行步骤、数据影响、失败处理及独立执行方式；[模块边界与解释链路](docs/design.md) 说明各层职责与扩展准则。

运行离线检查，不访问或修改部署环境：

```bash
python3 -m unittest discover -s tests -v
python3 starter.py --help
```
