# OpenAI 账号自动登录与凭证运营

此迁移提供账号、密码、TOTP 密钥录入，异步登录授权、Codex 凭据导入、加密保存重登资料、巡检与失效自动重登。首次登录导入和已有 OAuth 账号的重登登记均需要邮箱、密码及验证器的长期 TOTP 密钥，六位临时验证码不能用于长期自动重登。编辑已经保存的密码或 TOTP 密钥时，字段留空表示保留原值；此登录模式不支持省略 TOTP 密钥。

登录由管理员明确配置的 HTTPS 服务执行。首次登录由 API 调用服务；后续重登由本仓库的独立 Worker 领取任务后调用同一服务。默认服务地址为空，不内置第三方地址、不下载外部运行包，也不迁移源项目的本地协议登录实现。需要自己的服务或经确认可信、兼容下述协议的服务。该服务会接收邮箱、密码及 TOTP 密钥。

## 启用顺序

1. 部署包含此迁移的 API 与前端，让 API 完成数据库迁移。保留原数据库、Redis、持久目录和既有密钥。
2. 配置并启动下述 Worker。API 与 Worker 的 `OPENAI_REAUTH_WORKER_TOKEN` 必须一致，至少 32 个字符。
3. 在「凭证运营」中确认凭据加密已就绪。未设置固定服务器加密密钥时，使用页面的「一键启用」初始化专用持久密钥。
4. 在「重登服务」配置 HTTPS 地址及需要的请求头。地址不允许内嵌用户名密码、查询串或片段。保存前确认服务接收方与用途。
5. 进入「账号管理 → GPT 自动授权」，输入账号资料并登录导入。保持自动巡检和自动重登开关开启，确认导入结果与凭证运营登记均成功。原有「账号管理」子页面继续管理已导入账号。
6. 在「凭证运营」查看 Worker 在线状态，手动巡检一次，确认账号身份、代理及分组。真实账号验收应使用专门的测试账号。

账号导入与凭证运营登记是分开的请求。如果账号创建成功但登记失败，保留该行登录结果，重试登记即可，无需重复登录。已有账号会按身份去重，但仍需确认重登资料登记成功。

## Worker 部署

Worker 使用 Python 3.10 或更新版本的标准库，不需要 Node.js、浏览器、登录协议仓库或额外 Python 包。

| 变量 | 含义 |
|---|---|
| `OPENAI_REAUTH_WORKER_TOKEN` | API 与 Worker 共享的内部鉴权令牌，至少 32 字符；不等同于凭据加密密钥 |
| `SUB2API_BASE_URL` | API 地址，默认 `http://127.0.0.1:8080`；非本机必须 HTTPS |
| `OPENAI_REAUTH_WORKER_ID` | 可选实例标识，最多 128 字符；每台 Worker 应唯一 |
| `OPENAI_REAUTH_CONCURRENCY` | 初始并发数 1–16，默认 3；后台保存的并发设置优先 |
| `OPENAI_REAUTH_POLL_SECONDS` | 空队列轮询间隔，默认 5 秒 |
| `OPENAI_REAUTH_REQUEST_TIMEOUT` | 单次 API 请求超时，默认 30 秒 |

首次登录和后续重登都只连接配置的服务。Worker 不向服务发送 API 内部令牌、数据库口令或账号业务代理。请求不会跟随重定向。任务只支持 `session_studio` 引擎的 `password_totp` 模式；源项目的 `local_worker`、邮箱 OTP URL、Excel/SIWC 授权、TOTP 轮换和网页 Session 导出不在此 Worker 中实现。

### Docker Compose

仓库提供 [Compose 叠加配置](../deploy/docker-compose.reauth-worker.yml)。主程序镜像必须由包含本次迁移的代码构建，不能假定此前发布的 `latest` 已有新接口。

在仓库根目录构建主程序：

```bash
docker build -t sub2api:credential-login .
```

在部署目录原有 `.env` 中设置 `SUB2API_IMAGE=sub2api:credential-login`，并新增同一随机 `OPENAI_REAUTH_WORKER_TOKEN`，不要覆盖原有配置。随后执行：

```bash
cd deploy
docker compose -f docker-compose.yml -f docker-compose.reauth-worker.yml config --quiet
docker compose -f docker-compose.yml -f docker-compose.reauth-worker.yml up -d --build
```

若原部署用 `docker-compose.local.yml`，将命令中第一个文件替换成它，继续使用原数据目录。叠加文件为 API 与 Worker 注入同一令牌。Worker 共享 API 的网络命名空间，通过本机 8080 端口连接，不新增公开端口。如果修改 API 监听端口，需要同步修改叠加文件的 `SUB2API_BASE_URL`。

### systemd 或直接运行

参考 [环境变量模板](../deploy/reauth-worker.env.example) 与 [服务文件](../deploy/sub2api-openai-reauth-worker.service)。将脚本安装到 `/opt/sub2api/openai_oauth_reauth_worker.py`，环境文件放在 `/etc/sub2api/reauth-worker.env` 并限制为服务账户可读。主 API 的服务环境也必须设置相同令牌，修改后重启 API。

服务模板使用既有 `sub2api` 用户与 `/usr/bin/python3`；按实际部署调整用户名和 Python 路径。先进行无网络配置检查，再启动服务：

```bash
python3 /opt/sub2api/openai_oauth_reauth_worker.py --check
sudo systemctl daemon-reload
sudo systemctl enable --now sub2api-openai-reauth-worker.service
```

`--check` 从当前进程环境读取变量，不会自动读取环境文件，不会连接服务或领取任务。直接运行前须由进程管理器或当前 shell 注入变量。

### Windows 本地开发

仓库提供 [PowerShell 启动辅助](../tools/start-local-reauth.ps1)。它适用于当前本地 API `3000`、前端 `8080` 的布局，保留 `backend/config.yaml`、`frontend/.env` 和登录服务设置。先在仓库根目录初始化共享令牌，再做离线配置检查：

```powershell
.\tools\start-local-reauth.ps1 -Mode Init
.\tools\start-local-reauth.ps1 -Mode Check
```

`Init` 可重复执行，保留已存在的令牌。令牌仅保存在 Git 忽略的 `tools/.local/reauth-worker.env`；目录和文件的 Windows 权限限制为当前用户与 Administrators。脚本不输出令牌，也不将它写进命令行参数。`Check` 使用现有 Python Worker 的 `--check`，不会连接 API 或领取任务。需要 Python 3.10+，脚本优先使用 Windows 的 `py -3`。

启动 API 前，须确保 `backend/config.yaml` 对应的现有 PostgreSQL 和 Redis 已运行；本机 Redis 默认使用 `localhost:6379`。辅助脚本只管理 API/Worker 的启动环境，数据库和 Redis 应由既有服务或启动文件运行。准备启动时，先正常停止占用 API 端口的旧实例，然后在两个终端分别执行：

```powershell
.\tools\start-local-reauth.ps1 -Mode Api
.\tools\start-local-reauth.ps1 -Mode Worker
```

`Api` 从 `backend` 目录运行 `go run ./cmd/server/`，需要仓库对应的 Go 工具链。两个进程读取同一个令牌文件；脚本只在子进程运行期间临时注入环境变量，结束后恢复当前 PowerShell 的原值。需要更换 API 端口时，为两条命令传入相同的 `-ApiPort`，同时自行保持前端代理地址一致。脚本不会停止或重启现有进程；省略 `-Mode` 时仅执行 `Check`。

## 登录服务协议

API/Worker 向已配置地址发送 `POST` JSON：

```json
{
  "action": "start",
  "auth_mode": "password_2fa",
  "email": "test@example.invalid",
  "password": "<测试账号密码>",
  "mfa_secret": "<TOTP长期密钥>"
}
```

重登任务可额外携带 `expected_workspace`。服务应按正常授权流程返回目标身份；API 会检查 Token 声明之间及输入邮箱的一致性，首次导入缺失邮箱、账号或用户身份时拒绝入库。此检查依赖所配置登录服务的信任边界，不等同于独立验证 JWT 签名。请求头中的 `{{uuid}}` 在每次请求时替换为独立 UUID。

支持普通 JSON 结果或 NDJSON 事件流。NDJSON 的 `progress`、`heartbeat` 只代表进度，最终必须有 `result`：

```json
{"type":"progress","stage":"starting"}
{"type":"result","payload":{"credential":{"access_token":"<token>","refresh_token":"<token>","id_token":"<token>"}}}
```

普通 JSON 可直接返回 `{"credential":{...}}`。三个 OAuth Token 必须完整。重复 JSON 字段、超大响应、不完整结果和服务端拒绝均视为失败。密码、TOTP 和其他未经允许的响应字段不会写回账号普通凭据。

需要人工验证、账号退役或授权拒绝时，应返回明确错误。Worker 记录固定错误分类并结束当前任务，不实现验证码或安全挑战处理，也不自动切换服务或重复提交本次登录。服务端源码不包含在此次迁移中，仓库测试不能证明所配置服务可完成真实上游登录。

## 凭据、代理与运行状态

### 导出已保存的 2FA

在「账号管理 → 凭证运营」中，可以单独导出账号的当前 2FA，也可以勾选多个账号后使用「批量导出 2FA」。导出读取本项目已加密保存的长期 TOTP 密钥，不登录上游、不更改上游绑定，也不触发重登任务。

批量 TXT 每行默认采用 `邮箱----2FA密钥`，只有明确勾选包含密码时才采用 `邮箱----密码----2FA密钥`。缺少密钥或读取失败的账号会单独显示失败结果，不影响其他账号；含换行或分隔符的字段不会写入 TXT，以免生成无法正确导入的内容。导出窗口关闭后会清除页面中的明文结果。

导出接口仅对管理员开放，响应禁止缓存，审计记录不包含响应中的密码或密钥。导出文件含长期登录凭据，应按凭据文件保管。此功能不需要新的 Worker 或数据库迁移。

本次未迁移上游 2FA 自动更换执行器，因此页面不提供自动更换或候选密钥恢复入口。

密码与 TOTP 加密保存，页面只显示是否已保存。编辑时留空保留已存秘密。固定 `TOTP_ENCRYPTION_KEY` 的部署沿用原密钥；否则专用密钥位置为 `DATA_DIR/secrets/credential-operations.key`，容器默认在持久的 `/app/data` 下，文件权限应为 `0600`。数据库与密钥必须一起备份；多实例必须使用相同密钥，不可各自重新初始化。

首次登录和重登的出口由配置的登录服务决定，账号导入后的业务代理用于业务请求、Token 刷新和巡检。不能据此保证登录出口与业务代理 IP 相同。

巡检、Token 正常刷新与重新登录相互独立。巡检达到认证失败阈值，且账号启用自动重登、具有完整登录资料、未处于冷却或失败预算耗尽状态时，才创建任务。网络超时、普通权限拒绝或人工安全验证要求不应当作可无限重试的密码失效。

数据库中的任务唯一约束和租约防止重复领取，API 在写回时核对账号身份、任务归属及原凭据版本。重登成功后仍应等待新鲜巡检通过，确认状态恢复。Worker 断线后页面会显示离线；进程停止或任务结果丢失由租约机制回收，不能把进程退出当作登录成功。

## 验证与回退

离线 Worker 检查：

```bash
python3 -m unittest tools/test_openai_oauth_reauth_worker.py -v
```

测试使用合成账号和模拟服务，覆盖引擎声明、端点限制、JSON/NDJSON、结果完整性、字段过滤、服务拒绝、任务提交拒绝及错误脱敏。`--check` 只验证配置，测试通过不代表真实账号已经登录。

验收时检查：首次登录 → 导入成功 → 凭据登记成功 → 巡检正常；再用隔离测试账号触发认证失效，确认只产生一个重登任务、任务身份相符、Token 原子写回，随后巡检恢复。不要通过删除生产密钥或修改生产 Token 来测试。

回退前暂停自动巡检和自动重登，停止 Worker，并处理或等待活跃任务结束。保留数据库、凭据密钥和配置备份；回退二进制不会撤销数据库迁移。旧版本可能无法读取新专用密钥前缀，不能通过删除或重新生成密钥恢复兼容性。
