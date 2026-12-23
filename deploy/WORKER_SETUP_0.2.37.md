# 为现有 0.2.37 部署启用凭据 Worker

`enable_credential_worker.py` 用于已通过网页更新到 **0.2.37**、但容器基础镜像仍是旧版本的现有安装。它固定使用提交 `e21b087bbc06829ae2ddb16f0d6af2efd5356053` 对应的主程序和 Worker。

该辅助脚本针对以下布局进行严格检查：部署目录 `/opt/sub2api`，Compose 项目 `sub2api`，配置文件 `docker-compose.yml`，主程序容器 `sub2api`，以及已存在的 PostgreSQL 和 Redis 服务。遇到不同布局、已有 Worker 配置或运行配置漂移时，先停止并核对实际部署，不自动覆盖。

在服务器上以 root 身份使用 Python 3.10 或更新版本运行。检查和部署命令都需要访问 Docker 及部署目录。

```bash
python3 enable_credential_worker.py --check
python3 enable_credential_worker.py --apply
```

默认只执行检查。`--check` 不创建备份、不下载文件、不拉取镜像、不重建容器。它只输出脱敏的检查结果。

启动配置检查会按 Compose 规则处理 `command: null`、`entrypoint: null`（继承镜像默认值），并统一 Docker `User`、`WorkingDir` 的缺省字符串表示。显式空命令列表不作为默认值继承；实际启动配置不一致仍会停止，并仅报告字段名。若输出 `Preflight stopped; no deployment changes were made.`，表示失败发生在预检查阶段，尚未创建备份或修改部署。

`--apply` 会再次检查，再准备镜像、数据库备份、应用数据与配置副本。备份包含 `/app/data` 下的专用凭据密钥；现有 `.env` 中的固定密钥随配置备份保留。数据库备份是 PostgreSQL 一致性快照，数据目录是单独的文件备份，二者不构成跨介质原子快照。执行期间应暂停手工修改部署配置、凭据密钥或更新主程序。

随后脚本添加共享的 Worker 令牌，创建 `docker-compose.override.yml`，固定主程序镜像到 `0.2.37`，仅重新创建主程序并启动 Worker。PostgreSQL 和 Redis 继续使用原容器。主程序重建时会短暂中断请求。

正常执行后保留以下文件：

- 原有 `docker-compose.yml`、`.env` 和数据目录。
- 新增的 `docker-compose.override.yml` 和 `.reauth-worker`。
- 脚本输出的备份目录，其中包含敏感配置和数据，应仅由管理员读取。

若脚本失败，按输出提示检查；不要改用旧版 `enable-reauth-worker-0.2.35.sh`。重建开始后的失败不会自动退回 `0.2.24` 镜像，避免撤销网页更新或引入版本不兼容。

## 验收

1. 后台版本仍为 **0.2.37**，原有账号和设置正常。
2. 在「账号管理 → 凭证运营」确认 **Worker 在线**。
3. 对一个需要重登的账号执行手动重登，检查任务结果；成功后确认巡检恢复。
4. 保持目标账号的自动巡检、自动重登开关开启。认证失败阈值、冷却时间和失败预算仍按原有设置生效。

安装脚本成功不代表真实上游登录已经成功。登录服务仍使用后台已有配置，安装脚本不会更换接收账号凭据的服务。

以后更新主程序镜像时，也要更新 `docker-compose.override.yml` 中的固定镜像版本；使用明确的 `-f` 参数运行 Compose 时，应同时包含原文件和此叠加文件。
