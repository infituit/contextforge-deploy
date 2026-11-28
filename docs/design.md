# 模块边界与解释链路

## 目标

快速得到一套可用 ContextForge、初始管理 MCP 和操作 skill。共用版本化内容，环境自行提供地址、身份、密钥和运行数据。

## 边界

- `install/`：准备运行目录与启动服务。输出运行目录、Compose 资源和健康状态。不调用管理 API。
- `mcp/management/`：在指定的已有网关注册管理工具及 virtual server。消费 API Token，不启动 Docker、不签发身份、不改宿主机。
- `skills/`：面向 agent 的操作规则；不内嵌实例凭据、不负责服务部署。
- `mcp/`：实际新增上游的接入资料及必要文件；不是期望状态数据库。
- `starter.py`：只转发参数到模块，不复制业务逻辑。

## 快捷入口与底层行为

| 操作         | 实现                                  | 可检查的输入                                  | 外部效果                             | 验证                           |
| ------------ | ------------------------------------- | --------------------------------------------- | ------------------------------------ | ------------------------------ |
| prepare      | `install/docker-compose/install.py:prepare`            | `install/docker-compose/env.example`、邮箱、project、运行目录 | 在空目录生成 `.env` 和 Compose       | 文件权限与不覆盖测试           |
| up           | `install/docker-compose/install.py:start`              | 运行目录 `.env`、`compose.yaml`               | 拉镜像、设置卷根 owner、启动三个服务 | Compose config、服务健康检查   |
| admin 初始化 | `mcp/management/bootstrap.py`         | 管理定义、目标 URL、私密 Token 文件           | 注册管理工具与 virtual server        | API 读回；客户端实际调用另验证 |
| 日常管理     | `skills/contextforge-manage/SKILL.md` | 当前 MCP schema 与用户要求                    | 仅执行明确要求的资源变更             | 读回、工具发现和无副作用调用   |

遇到失败应能停在具体模块定位，不用“重跑所有步骤”代替判断。部署重试不重新生成秘密，管理初始化重试不删除数据库。

## 扩展准则

先增加实际需要的内容，再抽取已出现的重复模式。新增 MCP 优先使用现有管理能力，并在 `mcp/` 说明差异；无需调整部署模块。没有明确需求时不增加插件注册层、通用 DSL、后台同步或多环境调度。

版本更新先核对镜像与 API、数据库兼容性，再更新对应模块；不要用可变 latest 标签掩盖版本差异。内部实现细节可以被快捷入口隐藏，但其输入、命令、数据影响及失败恢复必须仍可在模块文档找到。
