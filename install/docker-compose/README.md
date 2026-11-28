# ContextForge 部署

本模块只负责 Gateway、Web UI 和 Redis 的运行，不注册 MCP，不修改 Docker daemon、代理、CPU 或客户端配置。

## 环境与参数

需要 Docker Engine、支持 `--wait` 的 Compose v2、Python 3.9+。锁定的 amd64 Gateway 镜像要求 x86-64-v3；虚拟机必须暴露所需 CPU 指令集。遇到 `Fatal glibc error: CPU does not support x86-64-v3` 时应检查虚拟机 CPU 类型，而不是反复重启容器。

```bash
python3 install/docker-compose/install.py prepare --dir ~/docker-compose/contextforge --email admin@example.com
# 私密编辑器检查生成的 .env，再启动：
python3 install/docker-compose/install.py up --dir ~/docker-compose/contextforge
```

`prepare` 只接受空目录，生成权限 0600 的 `.env`，复制版本化 Compose，不显示密码。不接受已有目录内容是为了防止覆盖密钥；已部署实例直接用 `up`，不要重新 prepare。

| `.env` 参数                                 | 默认 / 用途                                                                 |
| ------------------------------------------- | --------------------------------------------------------------------------- |
| `COMPOSE_PROJECT_NAME`                      | `contextforge`；同一 Docker 主机多个实例须不同                              |
| `BIND_ADDRESS`                              | `127.0.0.1`；可按可信网络需求显式调整                                       |
| `GATEWAY_PORT` / `WEB_UI_PORT`              | `4444` / `3001`；同机多实例须错开                                           |
| `PLATFORM_ADMIN_EMAIL`                      | prepare 的 `--email`；首次数据库初始化身份                                  |
| `PLATFORM_ADMIN_PASSWORD`                   | 随机初始密码；登录后数据库密码不会随 `.env` 修改而更新                      |
| `JWT_SECRET_KEY` / `AUTH_ENCRYPTION_SECRET` | 随机生成；后者必须随数据库一起保存，不能每次启动重建                        |
| `DEFAULT_USER_PASSWORD`                     | 随机生成的默认用户初始化密码                                                |
| `SECURE_COOKIES`                            | `false`，对应默认本地 HTTP；HTTPS 接入还需按 Web UI 文档设置 origin / proxy |

多个主机可各自使用相同默认 project；同机不要让两个目录用同一 project 操作同一数据卷。本模板不设置固定 container_name。Redis 不发布宿主机端口。

## 快捷操作到底做了什么

根入口 `starter.py install` 只转发参数到本模块。`up` 顺序如下，任何一步失败立即停止：

1. `docker compose config --quiet` 验证配置，不输出展开后的秘密。
2. `docker compose pull` 拉取锁定镜像。
3. 一次性容器以 root + CHOWN 将 `/data` 根目录 owner 设置为镜像用户 `10001:10001`，不递归改现有文件、不删除内容。
4. `docker compose up -d --wait --wait-timeout 240` 等待健康检查。
5. `docker compose ps` 展示状态。

所有命令均指定运行目录内 `compose.yaml`，不会取当前工作目录的其他 Compose 文件。可以不使用 Python 入口，进入运行目录逐条执行以上命令；权限步骤完整命令为：

```bash
docker compose run --pull never --rm --no-deps --user 0:0 --cap-add CHOWN \
  --entrypoint python3 contextforge -c 'import os; os.chown("/data", 10001, 10001)'
```

Gateway v1.1.1 和 Web UI 0.3.1 锁定 digest；Redis 为 7.4-alpine 标签。SQLite 单 worker、数据库缓存；Redis 仅保存 Web UI 会话。

`SSRF_ALLOW_LOCALHOST=true` 用于初始管理 MCP 的内部 REST 回连，它允许网关访问 loopback 服务，并非只放行一个 endpoint。这里明确启用，不关闭全部 SSRF 保护。管理工具目标为容器内 `127.0.0.1:4444`，与客户端连接地址不是一回事。

## 验证、故障与维护

默认地址：Web UI `http://127.0.0.1:3001/app/login`，Gateway `http://127.0.0.1:4444`。远程可用 SSH 隧道访问。显式绑定非 loopback 时，确认网络可信；不要将管理凭据经公网明文传输。

```bash
curl --fail http://127.0.0.1:4444/health
curl --fail http://127.0.0.1:3001/healthz
python3 install/docker-compose/install.py status --dir ~/docker-compose/contextforge
python3 install/docker-compose/install.py stop --dir ~/docker-compose/contextforge
```

- 拉取失败：检查 Docker daemon 的代理，而不仅是当前 shell。脚本不设置全局代理、不重启 Docker。
- 目录权限失败：检查卷与镜像 UID；不对未知数据递归 chown。
- 启动失败：运行目录执行 `docker compose ps`、`docker compose logs --tail 100`，按失败服务定位；日志可能含敏感内容，分享前检查。
- `up` 不自动升级固定版本，不清空账号，也不修复数据库迁移。
- 更新时审查模板差异再同步 `compose.yaml`，保留 `.env`、project 和卷名；不要直接覆盖整个运行目录。
- 数据卷为 `<project>_contextforge_data` 和 `<project>_web_ui_redis_data`。备份 SQLite 前停止整个 stack，备份完整卷与 `.env`；Redis 会话也包含 Token。
- 不执行 `down -v`；停止不会删除数据。恢复必须匹配数据库、加密密钥和镜像版本。

## 上游资料

- [ContextForge v1.1.1](https://github.com/IBM/mcp-context-forge/tree/v1.1.1)
- [Web UI v0.3.1 Docker 部署](https://github.com/contextforge-org/contextforge-web-ui/blob/v0.3.1/docs/DOCKER.md)
