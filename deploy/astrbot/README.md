# Velora QQ 群助手（AstrBot + OneBot v11）

使用现成的 AstrBot 4.30.5、内置 OneBot v11 适配器与 `astrbot_plugin_velora`。参考用户提供的 MaiBot 包中 `sub2_adapter.py` 的指令和签名封装，在本项目实现相应业务。**不运行 MaiBot，不引入原包的外部服务、账号、SSH、数据库或第三方图像接口。** 仓库不分发客户端；只有常驻窗口中的「启动并扫码」或一次性 `--napcat-node` 会启动独立 Windows NapCat。

```text
群内 @ / 私聊绑定 → 本机 QQ 协议端（如 NapCat）→ OneBot v11 反向 WebSocket → AstrBot 插件
                                                              ↓ 本机签名 HTTP
浏览器 → 已登录 Velora → /api/v1/user/qq-binding          Velora /api/v1/bot/* → PostgreSQL / Redis
```

## 正式网站与机器人分开运行

正式站不要运行 `start-qq-resident.cmd` 或 `start-qq-local.cmd`。首选在**同一台 Linux 服务器**上使用独立 Docker Compose 项目 `velora-qq`，不向公网开放 QQ 端口。另一台 Windows 机器加私有通道是备选。见 [同机部署、客户端要求与停机验收](PRODUCTION.md)。

## Windows 常驻群助手（仅本地联调）

双击根目录 **`start-qq-resident.cmd`**。打开窗口本身不会登录 QQ、发送消息或启动网站。使用下文配置的 `bot`、`group` 和 `test_sender`，三个字段都必填。该入口在本地开发站验证真实业务指令，不是 `PROBE` 收发测试，也不是正式站启动器。

1. 核对窗口中的三个号码，确认 `backend/config.yaml` 指向本机**开发库**，已备份需要保留的数据，并确认允许在该群回复。点 **启动并扫码** 会运行下文的本机网站（包含数据库迁移）和独立版客户端。端口占用、已有本机网站或扫码实例时会停止，不抢占其他进程。
2. 用机器人 QQ 扫描二维码，在手机上核对设备并确认。**「网站就绪」不表示 QQ 已连接。** 收到扫码通知 90 秒后仍未确认，助手会提示检查手机，并继续等候。不再有确认页时可以手动点 **重新获取登录码**，只替换未登录的 QQ 客户端。看到「机器人 · 已连接」后，用指定测试 QQ 在群中 @机器人 发送「帮助」，无需先绑定。要绑定时点 **打开绑定页**，用本机普通网站用户登录，选择 **生成绑定指令**。用 `test_sender` 对应的另一个 QQ 把整条指令私聊发给网页显示的机器人。回网页看结果，**不必等待机器人回复**，不要把指令发到群里。
3. 绑定后，可用测试 QQ 在指定群里通过 QQ 的 @ 功能选择机器人，发送「签到」「帮助」等指令。「联调」不是业务指令。群回复对全群可见，余额等只走私聊。窗口可最小化，不会在处理一条消息后退出。OneBot 断开时由本次 NapCat 尝试重连原监听端（重试间隔 5 秒）。
4. 点 **停止运行** 或关闭窗口，结束这次启动的进程并清理临时 QQ 目录。常驻只保持本次运行，不复制或复用旧 QQ 登录数据，不注册开机启动。完全退出、客户端崩溃或 QQ 要求重新验证时仍须重新登录。修改 `qq.local.json` 后请重新打开窗口核对；运行时检测到配置变化会停止，不会自动切换账号。

**回复慢还是掉线？** 「已连接」只说明助手与本机 OneBot 的连接正常，不代表 QQ 已送达。先用指定测试号在群内 @机器人 发送「帮助」；它不查网站、不发私聊。测试人模式下，窗口只显示固定的阶段提示，不输出原消息。

| 窗口提示 | 含义和操作 |
| --- | --- |
| 网站请求已等待 1 秒 | 还在等网站接口。可直接打开网页核对结果；不要连续重复签到或申请绑定码。 |
| 私聊仍在等回执 | 私聊请求还没得到客户端确认，群回复不再等它。先看 QQ 私聊，没收到也可在网站查看。 |
| 群回复已等待客户端确认 1 秒 | 正在等群回复的回执。和私聊回执相互独立，不代表连接已断。 |
| 断线重连中 | 本机 OneBot 确已断开。保留助手窗口等待自动重连，不要先停止或重新扫码。 |

业务模式只在本地解析机器人自己的 @。网站查询完成后，余额、邀请和备用绑定码的群提示最多等私聊回执 1 秒，不是从用户发消息起的送达承诺。超出后只在群里提示「确认中」；后台从开始发送算起最多等 20 秒，迟到回执不会触发重复私聊或第二条群回复。最多同时等待 16 个这类私聊。回执超时后释放对应记录，断线后不重放。一次性「联调」探针不使用该策略。

**网站提示「当前后端版本较旧」怎么办？** Vite 可以自动加载前端改动，但 Go 后端需要重新编译。先确认本机开发库已备份，再按下表操作。网站就绪后刷新 `/admin/checkin`，确认规则可编辑、日期和用户可筛选。只改签到规则时直接保存即可，不用重启。

| 场景 | 操作 | QQ 连接 |
| --- | --- | --- |
| 只更新网站代码 | 点 **更新网站**。先编译到独立文件，编译成功后才短暂重启前后端并应用待执行的数据库迁移。 | 保留 |
| 只想重启网站进程 | 点 **重启网站**，使用上次成功启动的后端，不重新编译。 | 保留 |
| 旧窗口没有「更新网站」，或改了助手、机器人插件 | 停止运行并关闭旧窗口，重新打开 `start-qq-resident.cmd`，点 **启动并扫码**。启动时已编译新后端，无需再点更新。 | 机器人重新扫码一次，用户无需重新绑定 |

两个网站按钮都不重载 AstrBot 插件，也不重启 Redis 或切换签名配置。编译失败不会停止原网站；若新版本启动失败，请检查本次错误和迁移兼容性，再决定修复后重新更新或重启上一次的程序。重启程序不会回滚数据库迁移。

需要下文列出的 Windows 依赖、已校验的独立版包和 Python `pythonw.exe`。独立版在本机联网运行，并非隔离沙箱。切勿将登录二维码、配置、私聊或原始日志发给他人。原有 `start-qq-local.cmd` 和单次联调的发送确认规则保持不变。

## Windows 本地启动（整个项目）

仓库根目录的 `start-qq-local.cmd` 是独立开发入口。**默认不启动 NapCat、不登录 QQ、不需要官方机器人 AppID。** 只准备网站和群助手；真实 QQ 收发还需要独立核验过的 OneBot v11 协议端。不要运行旧容器导出的程序、脚本、插件或登录态。

在已配好的机器上，从仓库根目录打开 PowerShell：

```powershell
.\start-qq-local.cmd --check      # 可另开窗口运行，完成后退出，不用停止已有服务
.\start-qq-local.cmd --napcat-check  # 另测 Docker 隔离通道，使用断网容器，不运行旧包
.\start-qq-local.cmd --napcat-guard-check  # 实测内核出站限制，需本机已构建防火墙助手
.\start-qq-local.cmd              # 正常启动，也可以双击此文件
```

- **自检**可与正常服务同时运行。使用 `Program Files\PostgreSQL\18\bin` 下的工具，在 `output/astrbot-local/` 新建临时 PostgreSQL，使用独立的后端程序、Vite 缓存、Redis、机器人配置和随机本机端口。仅在临时库开启注册、签到奖励与邀请，模拟 OneBot 事件，经过网站代理验证注册登录、网站发起绑定、群内误发指令不处理、私聊回信失败仍可绑定、备用码、重新编译并切换网站后端后继续使用同一连接、签到开关、跨端去重、并发领取、余额、邀请、解绑及断线重连。自检不会连接开发库、操作现有浏览器或向 QQ 发消息。通过不代表 NapCat 已连接或 QQ 已收到消息。
- **正常启动**要求 `backend/.installed` 存在、`backend/config.yaml` 指向已经启动的本机 PostgreSQL 开发库。后端会执行项目的常规数据库迁移，包含 `254_qq_club.sql` 和 `255_qq_web_pairing.sql`。先确认是开发库并备份需要保留的数据，不能用生产库或生产转发端口。启动器不会修改该配置文件。
- 看到四个服务就绪后，在运行项目的电脑上用**普通网站用户**登录 `http://127.0.0.1:8080/qq-binding`。管理员没有此菜单。开发模式下，私聊给出的绑定和邀请链接也只指向这台电脑，不适用于其他群成员的设备。
- 保留窗口，按 **Ctrl+C** 停止本次服务。已占用的端口不会被接管。网站绑定、签到和限时指令的摘要保存在 PostgreSQL。停止服务不会延长指令有效期。备用码等临时缓存保存在独立的无持久化 Redis，停止后失效。启动日志保存在当前机器人专用目录下，请勿公开。

| 服务 | 本机端点 |
| --- | --- |
| Vite 网页 | `http://127.0.0.1:8080`，`/api` 转发到本次后端 |
| Go 后端 | `http://127.0.0.1:3000` |
| AstrBot | `ws://127.0.0.1:6210/ws`，只处理指定群的 @ 指令和发给指定机器人的私聊绑定指令 |
| 临时 Redis | `127.0.0.1:16379`，每次随机密码，不读机器上的 Redis 存档 |

窗口里的「等待 OneBot 客户端连接」表示网站已启动、机器人尚未接入。「OneBot 客户端已连接」仅证明本机协议连接通过校验，不能证明 QQ 在线或群消息送达。请先按下文的隔离验收顺序测试，不要在真实群里做首次试验。

### 在另一台开发机上准备配置

需先准备好项目的 Go 工具链和本机依赖缓存（启动时 `GOPROXY=off` 重新编译）、Node、`frontend` 依赖、下方 PowerShell 示例中的 `output/astrbot-local/venv` 以及已核实来源的本机 Redis。手动创建 `output/astrbot-local/windows/qq.local.json`，示例数字请替换：

```json
{
  "group": "334378441",
  "bot": "3916619461",
  "test_sender": "请填写另一个测试 QQ 号",
  "redis_exe": "D:\\Redis\\redis-server.exe",
  "redis_sha256": "填写已核对的64位十六进制SHA256"
}
```

`Get-FileHash -Algorithm SHA256 -LiteralPath 'D:\Redis\redis-server.exe'` 可检查文件指纹。指纹只能用于发现文件变化，不能独立证明来源安全。群号和专用小号是 5–12 位数字字符串，无需 QQ 密码。

`test_sender` 是限定测试阶段的 QQ 号，必须与 `bot` 不同。设置后，只有该账号的私聊绑定指令和指定群内的 @ 指令有效。常驻模式要求此字段；常规模式不设时不限定测试人，好友私聊不代表已核验群成员身份。不要为了排错删掉限制。自检用虚构测试人，并验证拒绝另一个群成员。配置修改不会热更新，**只有在原窗口中正常结束旧实例、重新启动后，常规服务才会使用新账号和测试人限制**。

只生成配置可执行 `.\start-qq-local.cmd --init-only`。启动器按 Windows 账户和机器人在 `output/astrbot-local/windows/user-<账户标识>/bot-<机器人标识>/` 下创建独立的 `profile/` 和 `client/`。原单账号目录仅对原号保留兼容；切号不覆盖旧文件、不复用令牌。不会读取旧版共享目录或 `~/.velora-astrbot` 中的令牌，也无需管理员权限。如果旧版启动报 `.start.lock` 拒绝访问，直接用日常 Windows 账户重新启动即可，不要删锁或开放目录权限。

### Windows 独立版 NapCat + AstrBot（真实扫码、一次联调）

```powershell
.\start-qq-local.cmd --napcat-node
# 专门测试回复：未在交互终端确认时直接取消，不显示二维码
.\start-qq-local.cmd --napcat-node --require-reply
```

本机已准备的文件为 `output/astrbot-local/napcat-41842/NapCat.Shell.Windows.Node.zip`，来源为 [v4.18.42 的历史镜像](https://github.com/XingYunStar/NapCatQQ/releases/tag/v4.18.42)。仅支持 SHA-256 `77397ac38d66f46383e48f08f35d5f9d37ec575c22069f62d6c600e73b4521ed` 的整包；不自动下载。需要 Windows x64、项目的 Python 3.12 环境、Tk 和 pywin32。不要改名替换成 Shell 包，也不用修改本机 QQ、手工复制 DLL 或更换系统 Node。

1. 确认上面配置中的 `group`、`bot` 和 `test_sender`。默认按回车或非交互运行时只收。要测试回复，在真实终端按提示输入 `PROBE 群号`（将群号换成数字）。可加 `--require-reply` 防止误入只收模式：这个参数不授权发送，直接回车、非交互或确认不匹配都在扫码前停止。两种方式都不接网站、不动现有服务。
2. 等待「Velora · QQ 本机联调」窗口。手机 QQ 切换到 `bot` 对应的小号，用 QQ 内的「扫一扫」扫描本机窗口当前的码，核对设备并确认。登录日常电脑版 QQ 不会自动登录这个临时实例。不要截图或转发登录码。如需取消，关闭这个窗口。
   - 新码会标明序号。停在「等待扫码」表示尚未收到该码的扫码通知；「已收到扫码通知」还不是登录成功。登录确认和 OneBot 连接分开显示。扫码前二维码过期可自动刷新；一旦收到扫码通知，本轮就不再展示新码，保留本次失败阶段及可安全显示的短错误码。如有迟到的登录确认，仍会继续连接。遇到失败只提供提示文字，不提供二维码、验证码、链接、原始日志或配置。
   - 如果登录后提示「扫码账号与配置的机器人 QQ 不一致」，本轮已停止。请核对 `qq.local.json` 的 `bot` 和手机 QQ 当前账号；`test_sender` 只负责稍后在群内发指令。不要复制或改名 OneBot 配置来切换账号。
3. 看到「OneBot 已连接」后，使用 `test_sender` 在指定群里真正 @机器人，正文只写「联调」。只收模式在本机提示结果，不在 QQ 中回复。回复模式最多一条固定私聊和一条固定群回复；终端分别显示私聊和群回复的客户端回执，须另外核对实际收件。测试结束或约 10 分钟超时后清理本次目录，下次需重新扫码。

此命令用发行包配套的 Node 和 `index.js`，只提取必要组件到新的临时目录，单独指定 QQ 数据和 NapCat 配置目录。校验 AstrBot 生成的临时回环连接；不带旧容器文件、登录态、启动批处理、可选原生扩展、插件和管理面板。主程序在本机联网运行，**这不是进程隔离**。发行镜像摘要只能确认文件一致；独立版含 NapCat 项目自带、未签名的运行库，不能据此保证安全。普通 `--napcat-direct` 则只启动接收端。

### Windows 本机直连（不使用 Docker）

在 `qq.local.json` 指定 `group`、`bot` 和不同的 `test_sender` 后运行：

```powershell
.\start-qq-local.cmd --napcat-direct
```

这个命令运行真实 AstrBot，不模拟客户端，也**不安装或启动 NapCat**。使用新的临时配置、随机回环端口和一次性令牌，可以和已经运行的 6210、网站共存。检查不连接网站，不使用网站签名密钥，不改变旧实例的账号。正常退出、取消或超时会清理本次配置。切换到常规业务仍需正常重启原项目，不能复用本次配置。

1. 提示时直接回车为**只收**，重定向输入同样只收。仅在本机交互终端输入提示中的 `PROBE 群号` 才允许本次发送一条固定私聊和一条固定群回复。输入其他非空内容取消。该授权仅限本次指定的群、机器人和测试人。
2. 使用独立核验过的、能正常登录的本机 OneBot v11 客户端，使用终端**这一次**显示的 `client` 目录中的四个文件。不要分享文件、把它们写入旧账号目录或沿用上次的端口。普通 QQ 客户端本身不会连接 OneBot。
3. 等待「OneBot 已连接」，让 `test_sender` 在指定群用 QQ 的 @ 功能选中 `bot`，输入「联调」。只收模式在识别事件后就结束，连成员查询也不会发送。允许回复时，需本人分别核对群和私聊实收。未接入客户端或未收到对应事件会在约 10 分钟后超时。

此方式限制 AstrBot 处理的消息和动作，**不能**约束单独运行的第三方程序访问本机文件或联网。不要运行未经核验的启动器、旧插件、注入组件或带登录态的目录。没有已核验的协议端时，仅能确认监听已启动，不能确认 QQ 收发。

### Windows Docker 隔离联调（可选）

下面四个选项都不启动 QQ 或 NapCat，不使用常规实例的 `profile`、`client` 或 6210。Docker 容器里的 `127.0.0.1` 并不是 Windows 主机。中转程序在容器内回环地址只接受一条连接，经本地 Docker 管道把字节交给 Windows 上的临时回环监听。没有宿主端口发布，也不把 Docker 管道挂进容器。WebSocket 只接纳此次核验过的中转连接和临时 Token，其他本地进程即使持有 Token 也不能直接拨入。

| 命令 | 访问范围 | 检查结果的含义 |
| --- | --- | --- |
| `start-qq-local.cmd --napcat-check` | 两轮均为断网容器和虚构账号。先测一次固定收发，再新建临时网站、AstrBot、Redis 和 PostgreSQL，走网站取码。 | 核对私聊正文、群回复和两端回执；不能证明真实 QQ 可用。 |
| `start-qq-local.cmd --napcat-guard-check` | 在临时 `--internal` 网桥上创建两个受控 TCP 监听端口，用同一套内核规则只放行其一，不使用真实账号或公网目标。 | 验证静态地址映射、放行、阻断、6 秒后放行失效和回环双向收发。不是 QQ 在线证明。 |
| `start-qq-local.cmd --napcat-probe` | 另备已核准的协议端。优先用独立测试群，已配置 `test_sender` 时不可换人。只允许该人 `@小号 联调` 一次；不连接网站。 | 客户端确认发送不等于到达。两条消息必须在 QQ 亲自核对。 |
| `start-qq-local.cmd --napcat-lab` | 在确认收发后单独启动；仍拒绝官方群。用临时网站注册测试用户，仅授权的测试人可在测试群 `@小号 绑定`、签到、查余额/邀请和请求解绑。 | 登录临时站点核对绑定、签到、解绑。临时站的密码、余额、邀请和绑定均不进入开发库。 |

**Docker 模式下配置群的一次性收发例外**：仅 `--napcat-probe` 的真实隔离通道、已指定 `test_sender`、且在交互终端再次输入 `PROBE <群号>` 时，才允许在配置群收发一次。确认仅关联本次群号、机器人和测试人；固定群回复对全群可见。只有在能向该群发送测试消息时才确认。拒绝重定向输入，不保存授权，不开放网站。`--napcat-lab`、便携包和 `start.py --probe` 仍拒绝配置群。

**断网检查**要求本机 Docker Desktop 的 Linux 引擎及固定 `linux/amd64` 镜像 `node@sha256:1e2a191da7ef812346099744c3eabe9206ad21fdde53e9c2f5d2eaa76aeb60e0`，还需满足 `--check` 的工具链要求。仅执行本目录的 `onebot_pipe.cjs` 与 `onebot_fixture.cjs`。禁止自动拉取镜像；无宿主挂载，临时凭据经标准输入传给模拟端，不进入命令行、环境变量或 Docker 日志。检查只限制通道容器的网络，不改变整台电脑的网络设置。

**真实联调的前置条件**（缺项即停止，不通过改成 `host`、普通网桥或开放 6210 来解决）：

1. 先取得来源、完整性、用途授权均可核实的全新 OneBot v11 客户端镜像。需能在非 root、只读文件系统下读取独立配置、禁用插件和管理面板，并支持在自己的终端由本人登录。不得使用旧容器、旧脚本、QQ 登录数据或旧 ZIP。**镜像 ID 只防止选错或替换，不能证明来源或授权。**
2. 按下方说明准备防火墙助手和名为 `velora-qq-egress` 的本地专用网桥。`--napcat-guard-check` 必须通过。网桥本身不限制公网目标，不能把协议端单独接到该网桥上。启动器不修改宿主防火墙，不自动创建联网网桥。
3. 在本机 `qq.local.json` 中另外填写 `onebot_image_id`（已核准客户端本机镜像的完整 `sha256:` ID，不是标签、旧 ZIP 指纹或助手 ID）、`onebot_network_id`（核准网桥的 64 位 ID）及 `onebot_egress`（单独核准的 QQ 通信目标，格式见下方）。缺少任一项都不开放真实联调。
4. 真实模式启动后，在第二个本机终端由本人启动**已核准的独立客户端**。仅使用窗口给出的当次 `--name` 和 `--network=container:…`。要求 `--rm --pull=never --read-only --user=1000:1000 --cap-drop=ALL --security-opt=no-new-privileges:true --log-driver=none`，私有 IPC 和 PID，不添加权限、设备、其他卷或端口。只将窗口给出的临时 `client` 子目录只读绑定到客户端要求的配置位置。确需可写缓存的目录用限额内存文件系统，不挂载任何 QQ 资料。镜像不能满足要求就停止，不能放宽限制。不要将登录二维码、验证码或配置内容发送给任何人。
5. 首次连接时核对本次随机命名的客户端与中转容器的网络关系、镜像 ID、用户、挂载及权限。不符合则不向 Windows 传递握手。这个检查发生在外部客户端启动**之后**，并非启动前的恶意软件防护，更不能证明客户端上报的身份。协议端在 QQ 中仍可接触群消息与私聊，必须先独立确认可信。
6. 限一次连接、最多 10 分钟，断线需新开一轮。业务联调额外使用一层仅限测试人的消息过滤，替换下游凭据，不透传上游 Token。`Ctrl+C` 或会话结束时清理临时通道和本次临时服务。**另行退出自己启动的外部客户端**，项目不会停止其他容器。正式开通需要单独确认，联调不会自动转入常规实例。

#### 专用网桥和出站控制（Windows Docker Desktop Linux 引擎）

已准备好的本机只需执行 `--napcat-guard-check`。在另一台机器上，先检查本地 Docker CLI、上面的固定 Node 镜像和 [助手构建文件](onebot_guard.Dockerfile)；以下为**首次准备**，不要覆盖已有 ID 或接管同名网络。构建需要访问 Debian 签名软件源，构建上下文只有 Dockerfile，不能把项目作为上下文。Docker CLI 配置须为空，不使用远程 Docker 引擎、已有代理配置或私有仓库凭据。

```powershell
$base = 'output/astrbot-local/windows'
$pin = Join-Path $base 'onebot-guard.id'
if (Test-Path -LiteralPath $pin) { throw '已存在助手 ID，停止以免覆盖' }
$cli = New-Item -ItemType Directory -Path (Join-Path $base ('guard-cli-' + [guid]::NewGuid().ToString('N')))
$engine = @('--config', $cli.FullName, '--host', 'npipe:////./pipe/dockerDesktopLinuxEngine')
Get-Content -Raw deploy/astrbot/onebot_guard.Dockerfile | docker @engine build --pull=false --iidfile $pin -
if ($LASTEXITCODE) { throw '防火墙助手构建失败' }
.\start-qq-local.cmd --napcat-guard-check
if ($LASTEXITCODE) { throw '隔离验证失败' }
# 只在确认需要真实联调且不存在同名网桥时运行。核实返回的 ID，填入 onebot_network_id。
docker @engine network create --driver=bridge --ipv6=false --opt com.docker.network.bridge.enable_icc=false --opt com.docker.network.bridge.host_binding_ipv4=127.0.0.1 velora-qq-egress
```

`onebot_egress` 是 1–32 个对象组成的数组，每项仅有 `host`（已核准的小写 `qq.com` 子域名，不能是泛域名）、`ip`（固定公网 IPv4 字符串）、`port`（TCP 端口整数，排除 53 和 853）。**没有预置的真实 QQ 地址表**，不能猜测、自动学习或以放开整个网段来解决连接失败。核实目标的用途、地址归属和必要性后再填写。启动时 Windows 解析只能否决已过期的固定地址，不能增加许可；客户端通过共享的主机名映射访问，不能直接查询 Docker DNS。依赖动态地址、UDP、其他域名或额外端口的客户端可能无法运行，需另行核实。

每轮先查验中转容器的镜像、独立网桥和完整容器 ID。仅在该容器的网络命名空间内，一次性助手临时拥有 `NET_ADMIN`，不挂载任何目录。它通过 nftables 设置 IPv4/IPv6 默认拒绝策略并回读核对每条规则、放行目标及超时，然后退出。不会向 NapCat 或中转程序授予此权限。只有当次回环 TCP 端口和核准的 IPv4 + TCP 端口对可用；外部放行项由内核最多保留 600 秒，不依赖客户端主动退出。**断开后仍需本人立即退出独立客户端**，不要把停止 Windows 监听当成立刻撤销网络许可。失败时不显示接入参数、不降级到不受限的网络。

限制范围仅为本次网络命名空间，不包括 Windows 直接启动的客户端、其他容器或普通 `--napcat-config`。网络过滤不验证共享 IP 上的具体服务，也不检查加密消息内容，无法阻止客户端通过已获准的目标滥用账号。它不替代客户端来源和授权核验。请保护本机配置和 `onebot-guard.id`，不要将第三方镜像 ID 当作助手 ID。

### 常规本机配置和连接检查（不是隔离联调的配置）

普通 QQ 登录和网站登录都不会建立 OneBot 连接。启动器、便携收发测试及 `start.py --probe` 都会生成独立的 `client/` 导出目录。按 NapCat.Shell 4.18.2 的配置格式，目录内四份文件须配套使用：

| 文件 | 用途 |
| --- | --- |
| `onebot11_<小号>.json` | 仅一条本机反向 WebSocket，数组消息，不上报自身消息。含本次实例的随机 Token，勿分享或提交。 |
| `plugins.json` | 显式禁用 `napcat-plugin-builtin`。OneBot 的 `network.plugins` 为空并不会关闭这个插件。 |
| `webui.json` | 关闭管理面板和自动登录，限制面板地址为回环。 |
| `napcat.json` | 禁用 Packet 后端、自动校时、文件日志及可选绕过项。仅为配置请求，不能代替剔除原生扩展和系统隔离。 |

在同一 Windows 账户另开 PowerShell 执行 `.\start-qq-local.cmd --napcat-config` 可以核对当前账号已导出的配置，补齐缺失的限制文件，不重启网站、不改写已有配置、不运行 NapCat。遇到其他账号、额外文件或内容不符会停止，不要强行合并。全新启动或 `--init-only` 会自动生成上述四份文件。

**导出目录不等于安装目录。** 只能在独立核验来源、完整性和使用授权的全新专用实例中，核对版本后使用当次导出的四份文件。不要指向旧配置目录、复用登录态或装入旧插件；不要将任何客户端文件写回项目的导出目录。配置无法保证一个未经验证的程序遵守这些限制，也不限制 QQ 自身的出站网络。无法核验时停在模拟测试。

检查顺序：先确认启动窗口从「等待 OneBot 客户端连接」变为「OneBot 客户端已连接」，再按下方隔离验收顺序验证收发。绑定指令必须由用户自己的 QQ 私聊发送，不能用机器人号发给自己。群里只接收真正 @ 机器人的白名单指令。

## 连接后的操作

网站是主入口。普通用户登录后进入「QQ 绑定」（`/qq-binding`），在这里绑定、换绑、解绑、查看今日签到状态，也可以直接到仪表盘查余额或到邀请页管理邀请。支持经典、闪电兔和像素漫游。管理员不显示此菜单。群用于签到、交流和答疑，不要求用户先在群里公开发言。

### 推荐：从网站发起，用户主动私聊

1. 点 **生成绑定指令** → **复制绑定指令**。私聊对象以页面的机器人 QQ 为准。点 **打开私聊**，无法唤起 QQ 时，可复制机器人号搜索，或从指定群的成员列表打开私聊。
2. 只发送网页生成的整条纯文本指令（`绑定码 XXXX-XXXX-XXXX-XXXX`，含前缀和空格），不要附带引用、表情或图片。**只使用本人网站账户生成的指令**，不要转发、发到群里或替别人发送。若误发，请立即在网页取消并核对绑定状态。
3. 网站根据私聊发送者完成验证。返回网页后自动检查，也可点 **我已发送，查看结果**。看到脱敏 QQ 即可，机器人私聊回执不是绑定条件。指令一次有效，10 分钟过期；申请至少间隔 30 秒。刷新页面后原指令不再回显，已复制的仍可用。重新生成会替换旧指令。
4. **更换绑定 QQ**：用新 QQ 完成相同验证。在成功之前，旧 QQ 继续有效。取消、过期或冲突不会解除旧绑定；换绑和解绑不重置签到记录。每个 QQ 同时只能绑定一个网站账户，QQ 绑定不提供登录权限。

### 备用码与群内互动

如果无法主动私聊且机器人能向本人私聊发码，可用下方的 `绑定` 指令，再回网页展开「其他方式」。仅填写 QQ 号不能绑定。群内使用 QQ 的 @ 功能选中机器人本人，再输入一条指令；@全体、普通聊天、群里的绑定码和带媒体的指令都不处理。

| 群指令 | 连接 Velora 后的行为 |
| --- | --- |
| `绑定` | 机器人私聊发 12 位一次性备用码。在网页填写发指令的 QQ 号与该码。有效期 5 分钟，重新申请间隔 30 秒，新备用码覆盖旧备用码。 |
| `解绑` | 给出网站入口。必须登录网站确认解绑，不能直接从群里解绑。解绑会清除 QQ 号与绑定时间，但保留上次签到日期和连续天数。 |
| `签到` | 群内需要已绑定 QQ；网页版 `/checkin` 不要求绑定。两端共用充值门槛，按北京时间自然日共领一次。群里只展示连续天数和本次所得，不公开账户余额或充值差额。关闭时回复「签到功能暂未开启。」 |
| `余额` / `我的余额` | 只私聊发送发起人对应的 Velora 账户余额。 |
| `邀请` / `我的邀请` | 站点已开启邀请返利时，私聊发送专属注册链接、邀请人数、可用及累计返利。复用原站邀请关系，不等同于统计谁拉人进了 QQ 群。 |
| `帮助` | 列出插件已开启的指令。网站的邀请返利总开关仍由后端独立校验。 |

**收不到私聊怎么办？** 不必反复在群里取码。先从网页生成指令，主动私聊机器人。没有回信也应先看网页。如果仍在等待，检查私聊对象、发送账号、完整指令和过期时间。好友私聊或来自指定群且带有效来源群号的临时会话可用。QQ 不允许临时会话时，可尝试加机器人为好友，或使用备用码。普通私聊不会触发操作。

如果页面只有填写 QQ 和备用码的表单，确认已部署新版后端和插件，且双方配置了相同的机器人 QQ。单次收发测试、离线模式和 Docker 临时联调通道不开放私聊绑定。

**签到管理**：`/admin/checkin` 默认关闭。保存后网页和联网机器人共用同一开关，不需要重启。默认每天随机 $0.01～$0.05，第 3、7、15、30 天额外 $0.10、$0.30、$0.50、$3.00。连续期间每个节点只触发一次，断签后重算。可调整金额、节点、每人每月上限和全站每日预算（0 表示不限）。额度不足按剩余额度发放，耗尽仍计连续天数，不补发。奖励直接入余额，不计实充、不触发邀请返利。旧版只迁移最后一次签到和连续天数，不追发历史奖励。升级前后端及插件时请一同切换，避免旧版继续写原签到字段。

**充值门槛与记录**：升级后端时自动应用 `257_daily_checkin_min_recharge.sql`，已开通的站点默认仍不限充值。最低累计充值以美元填写，`0` 不限制；与用户管理「总充值」按已入账的余额充值、余额兑换码和管理员正向加款累计，不按当前余额判断，注册赠金、优惠码、签到奖励和邀请返利转入不计。未达标不记签到、不消耗机会，达标后当天可再试。奖励发放记录默认查询北京时间今天，可选择日期并按用户名、邮箱、用户 ID（`#数字` 精确匹配 ID）筛选；人数和金额跟随筛选，不受翻页影响。

「私聊发送未确认」不一定是权限问题。常驻窗口只显示固定的错误分类，如找不到收件人、发送失败、回执超时或消息编号无效。超时不代表未送达，先核对 QQ。签到需要绑定时，群内只给通用步骤，不依赖私聊。绑定码、余额和邀请链接始终只走私聊，失败也不会改发到群里。常驻版更新后端和插件后，需要在合适的时间完整停止旧实例，再重新打开启动器并扫码一次；普通用户每次绑定不需要给机器人重新扫码。

## Windows 验收顺序

**不要直接运行旧容器导出的程序、压缩包、插件、启动脚本或宿主脚本，不要导入旧的配置、登录态或密钥。** 旧环境有过插件被替换的记录；“已脱敏”不等于程序完整性验证。项目不分发 NapCat，常规入口也不会启动它。先跑文末不登录 QQ 的回归，无需任何旧文件。下方独立的运行时诊断会尝试执行通过固定摘要检查的客户端代码，不能与模拟测试混淆。

真实联调前，先独立核实新客户端的来源、完整性和使用授权。无法核实时停在模拟测试。使用没有生产凭据、共享目录或生产网络访问权限的干净 Windows 测试环境，两个进程在同一台测试机内以非管理员身份运行。只用专用机器人 QQ、独立测试群和测试发信账号。不要在原服务器上部署。若旧环境持有仍有效的登录态或密钥，先从可信设备撤销或轮换。

这套适配器只对接 OneBot v11，不使用腾讯官方机器人 AppID。协议端需要单独准备；网站后端、AstrBot 和下面的便携包都不能代替 QQ 客户端或替它保证安全。

| 步骤 | 运行内容 | 能证明什么 |
| --- | --- | --- |
| 1. 不登录 QQ | 便携包 `1-Offline.cmd`、`start-qq-local.cmd --check` 或文末的回归 | 检查协议收发、模拟群指令到网站的业务流程。不是实际 QQ 收发。 |
| 2. 隔离 Windows 测试群 | 在独立核验协议端之后用 `2-QQ-Test.cmd`，然后再用仓库里的 `start.py --probe` | 两次分开运行，使用各自的临时配置；收件人需要亲眼确认群回复和私聊。均不连接网站。 |
| 3. 隔离 Windows 业务联调 | 专用测试账号、测试群、测试后端和测试库 | 检查绑定/解绑、签到、余额和邀请。确认敏感内容不会进群。完成前不转 Linux 或生产。 |

### 可选：断网检查客户端的运行时兼容性（不是登录入口）

`napcat_offline.py` 只能在 Windows 本地 Docker Desktop 运行。需要本地独立核实的 `NapCat.Shell.zip` 4.18.2 及 `linuxqq_3.2.25-45758_amd64.deb`，摘要来自 `initialencounter/napcat.nix` 历史版本 `6495193a34cc494ebbe5d168aec111967376486c`，不是厂商签名。两个归档均核对完整 SHA-256，未通过则不构建。仅保留指定脚本、依赖和 QQ 运行库，不带入 NapCat 原生扩展、插件、管理面板静态页面、旧配置和登录数据，不执行安装包脚本。

首次准备时用上文的空 Docker CLI 配置和本地引擎参数 `$engine`，仅将 `napcat_deps.Dockerfile` 通过标准输入传给 `docker @engine build --pull=false --iidfile <新的依赖镜像ID文件> -`。这一步只从 Debian 签名源安装运行库，不使用两个归档。核实依赖镜像 ID 后再执行：

```powershell
# $shellZip、$qqDeb、$depsId 分别是两份安装包和已核对的依赖镜像 ID 文件路径。
output/astrbot-local/venv/Scripts/python.exe -E -s -B -X utf8 deploy/astrbot/napcat_offline.py --shell $shellZip --qq $qqDeb --deps-id $depsId
```

客户端诊断镜像只复制筛选出的文件，不执行构建脚本，默认入口拒绝启动。两次临时检查都限制为非 root、只读、无宿主挂载和 `--network=none`。先用 QQ 自带运行时查版本，确认支持后才尝试启动核心，最长 18 秒。失败时保留原有系统安全限制，不关闭沙箱、不额外授予容器权限。诊断镜像留在本机，不要上传，也**不要把它的 ID 配为 `onebot_image_id`**。即使诊断通过也不代表可以联网、登录或收发。

### 便携包：不带业务后台的收发测试

完整解压 `output/astrbot-local/windows-probe/Velora-QQ-Test-Win64.zip` 到新目录，见包中 `README.txt` 或 [操作说明](windows_probe_guide.txt)。自带 x64 Python，不用安装依赖。默认只模拟；真实模式仅监听随机本机端口，先绑定再生成配置，拒绝业务环境变量和默认常规实例。仅允许指定测试人 `@机器人 联调`，固定一条私聊和一条群状态回复，不查群成员、不加载 AstrBot。收到回执、用过的连接断开、超时或正常取消后清理本工具的临时目录；另行删除协议端使用的配置副本。

重建时，将 Python 官网 `python-3.14.11-embed-amd64.zip` 和 PyPI `websockets-15.0.1-py3-none-any.whl` 原文件放在 `output/astrbot-local/`。构建器核对固定的官方 SHA-256，只打包指定的运行时文件、纯 Python 库、收发代码和说明；不扫描本机虚拟环境或客户端目录。

```powershell
output/astrbot-local/venv/Scripts/python.exe -I -S -B -X utf8 deploy/astrbot/build_windows_probe.py
Get-FileHash -Algorithm SHA256 output/astrbot-local/windows-probe/Velora-QQ-Test-Win64.zip
```

将目标机计算的 SHA-256 与可信构建机上的 `.zip.sha256` 比对。这个摘要只针对本测试包，不是 NapCat 的校验值。

### 完整 AstrBot：只测一次群收发与私聊

从仓库根目录用已安装本目录锁定依赖的 Python 启动。在**未注入** `QQ_CLUB_BOT_SECRET` 和 `QQ_CLUB_BACKEND_PORT` 的独立 PowerShell 中执行，账号数字仅在本机输入：

```powershell
output/astrbot-local/venv/Scripts/python.exe -E -s -X utf8 -B deploy/astrbot/start.py --probe
```

1. 在本机按提示输入受保护的官方群号（已设 `QQ_CLUB_GROUP_ID` 时跳过）、独立测试群号、专用机器人 QQ 号、测试人 QQ 号。无需把号码写进命令行。启动器保护官方群和默认实例 `~/.velora-astrbot` 白名单中的群，拒绝常规实例端口、缺失的保护信息、`--state`、`--init-only` 和后台业务凭据。非默认位置的正式配置不会被自动发现。每次新建临时目录和随机 Token，不再复用旧测试目录。
2. 看到“仅本机使用”提示后，临时 `client` 目录里会有本次测试的四份配置。只在核实可信的空白专用实例中按其版本核对使用，不与常规模式混用，不覆盖已有实例。此测试连接默认 `ws://127.0.0.1:6200/ws`、`array`、不报告自身消息。不要分享含 Token 的文件。没有出现提示就停止，不从内部配置提取 Token 绕过检查。
3. 在客户端侧另行确认禁用插件、管理面板、其他监听和转发，仅转发必要测试消息。**OneBot 配置只管这条连接，不能约束独立程序或证明其安全。** Python 审计钩子限制联调进程的常规外连和启动外部程序，也不是系统沙箱。握手和事件中的身份由客户端提供，不能用白名单代替对客户端的信任。
4. 由指定测试人在测试群用 QQ 的 @ 功能选择机器人，发送 `@机器人 联调`。10 分钟内只接受一次，要求消息时间与本机相差不超过 60 秒。入口只允许带 Token、机器人 ID 匹配的 `Universal` 连接，先过滤群、发信人、@ 和文本，再交给 AstrBot。只准查询本群机器人自己的成员信息、向测试人发固定私聊、向测试群发固定状态，各一次。不连接 Velora，不处理绑定、签到、余额、链接或奖励。须由收件人确认私聊实际到达；私聊失败不会向群里补发。
5. 收到群回复回执、已使用的连接断开或 10 分钟到期时，联调端会关闭监听并清理导出的临时客户端配置。**不会关闭另一个 QQ 客户端**。断开测试客户端，按 Ctrl+C 退出 AstrBot，清除客户端侧的配置副本；再测要重新启动并使用新配置。Windows 实际收发确认后，再用独立测试库和测试后端验业务；不要直接切到 Linux 或生产。常规模式不响应 `联调`，也**不**启用此次一次性测试过滤器。

## 部署前提与开关

1. **默认关闭。** 后端 `QQ_CLUB_GROUP_ID`、`QQ_CLUB_BOT_SECRET`、`QQ_CLUB_BOT_ID` 均未设时不注册接口、不显示菜单。群号和密钥必须成对设置；加载时 QQ 字段校验失败仅停用此集成并告警。指定机器人 QQ 才显示网页生成指令入口，否则只提供备用码表单。更新后端时，原有迁移流程通过 `254_qq_club.sql` 建立 `qq_club_members`，再由 `255_qq_web_pairing.sql` 增加验证字段和索引（未启用也会迁移）。事先备份并测试迁移，前端、后端与插件一起更新。需要项目原有的 Redis 与 PostgreSQL。
2. Velora 后端与 AstrBot 必须能通过**同一网络命名空间的回环地址**直连。不要直接配置公网域名、外部反代地址或普通容器网桥地址。不同容器各自的 `127.0.0.1` 并不互通；分容器部署时需专门规划共享网络命名空间并隔离端口。公网反向代理拦截 `/api/v1/bot/` 前缀（例如 Nginx 的 `location ^~ /api/v1/bot/ { return 404; }`），不要拦截用户的 `/api/v1/user/qq-binding`。不要在网关、APM 或请求日志记录相关的请求体、响应体、签名及 QQ 身份头。
3. 使用专用随机密钥（建议至少 32 随机字节的无填充 base64url 文本，支持 32–128 位），由密钥管理器注入到两个服务，不能复用 OneBot Token、网站 JWT、管理员密钥或用户 API Key。不要写入仓库或前端。群号 5–12 位。连接模式仅支持一个官方群。

| 哪个进程 | 配置 | 说明 |
| --- | --- | --- |
| Velora 后端 | `QQ_CLUB_GROUP_ID` | 例如 `334378441`，和启动器 `--group` 一致 |
| Velora 后端和 AstrBot | `QQ_CLUB_BOT_SECRET` | 两端完全一致的专用密钥 |
| AstrBot | `QQ_CLUB_BACKEND_PORT` | 运行 Velora 后端的本机 HTTP 端口，例如 `8080`，不是前端开发端口 |
| Velora 后端和 AstrBot | `QQ_CLUB_BOT_ID` | 两端填写相同的专用机器人 QQ 号（Velora 默认 `3916619461`），Windows 常驻启动器自动注入。常规模式未指定时不启用网页指令。 |
| AstrBot | `QQ_CLUB_TESTER_ID` | 可选。仅允许该测试人的群指令与私聊绑定。启用时必须明确设置与测试人不同的 `QQ_CLUB_BOT_ID`。 |
| OneBot 客户端 | 反向 WS 地址和独立 Token | 启动器默认 `ws://127.0.0.1:6199/ws`，消息格式 `array`，使用专用目录内的 `onebot.token` |

### Windows / PowerShell

从仓库根目录执行。首次安装会从 PyPI 获取依赖，不等于运行时需要访问 PyPI。后端按原流程启动，**在其自己的服务配置中**注入群号、机器人 QQ 号和专用密钥。以下启动命令假定 AstrBot 进程已经独立注入相同的 `QQ_CLUB_BOT_SECRET`，不在终端输出密钥。

```powershell
uv venv --python 3.12 output/astrbot-local/venv
uv pip install --python output/astrbot-local/venv/Scripts/python.exe --default-index https://pypi.org/simple -r deploy/astrbot/requirements.txt
$env:QQ_CLUB_BACKEND_PORT = '8080'  # 按实际服务端口调整
$env:QQ_CLUB_BOT_ID = Read-Host '专用机器人 QQ 号'
output/astrbot-local/venv/Scripts/python.exe -X utf8 -B deploy/astrbot/start.py --group 334378441 --init-only
# 确认配置和权限后再启动
output/astrbot-local/venv/Scripts/python.exe -X utf8 -B deploy/astrbot/start.py --group 334378441
```

- `start.py` 默认使用当前用户的 `~/.velora-astrbot`，支持 `--state` 指定新的专用空目录。运行目录、插件配置和 `onebot.token` 仅允许运行账户读写。不要复用其他实例或直接运行 `astrbot run`。按 Ctrl+C 停止。
- `data/cmd_config.json` 和插件源码由启动器生成，不要手改。`data/config/astrbot_plugin_velora_config.json` 中的 `checkin`、`balance`、`invites` 默认为 `true`，改为 `false` 后重启可单独关闭；机器人帮助会同步隐藏对应指令。网页提供默认指令速查，不会自动读取独立运行的机器人本地开关。站点禁用邀请后，网页隐藏邀请，机器人拒绝该请求。
- **离线演示**：仅当 AstrBot 的 `QQ_CLUB_BACKEND_PORT` 与 `QQ_CLUB_BOT_SECRET` 都为空时，使用插件本地 KV 签到，邀请和余额只返回登录后的网站入口；不支持网站绑定。离线记录不合并到网站。连接配置不完整会拒绝启动；连接失败不会降级到离线签到。

## 数据流与限制

- 在 AstrBot 解析消息段之前过滤原始事件。只接受一个经 Token 验证的 `Universal` 反向 WS，核验机器人、发送人、消息时间及测试人限制。群内只收指定群的 `@机器人 + 文字指令`。连接模式下，好友私聊和指定群临时会话只提取格式严格匹配的绑定指令，不进入通用聊天处理。临时会话必须有正确的来源群号；好友私聊使用部署配置的群号标识站点，不据此宣称用户已入群。只允许向本人尝试一次固定内容私聊回执，失败不改发到群里。保留最多 512 个近期事件 ID 防重。**身份信息来自协议端，不证明提供它的进程可信。**
- 插件仅向 `http://127.0.0.1:<端口>/api/v1/bot/` 发送签名请求，动作限定为 `pair`、`challenge`、`status`、`checkin`、`balance`、`affiliate`。不向网站转发整段聊天、图片或 QQ 密码。后端校验回环连接、群号、请求签名、时间和防重放随机数，`pair` 另核验机器人号并按发送者限制每分钟 6 次。Redis 存备用码摘要、限流和短期防重放信息。网站的绑定、换绑和解绑使用已登录的普通用户身份，遵守站点二次验证与限流设置。
- `POST /api/v1/user/qq-binding/pairing` 只在申请时返回明文指令码；`GET /api/v1/user/qq-binding` 返回绑定和申请状态，不回显码。网页等待期间每 3 秒检查一次，切到后台暂停，返回时检查。`DELETE /api/v1/user/qq-binding/pairing` 按申请 ID 取消，不会取消另一标签页生成的新申请。不要记录指令、将其放入链接或写入浏览器持久存储。
- 网站公开配置只增加 `qq_club_enabled`。网站展示脱敏 QQ；后端为按 QQ 识别用户而存完整绑定关系，需限制数据库和备份访问。插件不直连网站数据库。聊天中的 `https://velora-api.com/qq-binding`、`/affiliate`、`/dashboard` 和 `/register?aff=…` 是发给用户点击的链接，不是插件上传目标。
- 专用配置关闭 AI 提供商、自动聊天、群学习和历史、图片分析、文转图、主动回复、WebUI、内置命令、追踪和指标上报。不安装其他业务插件。AstrBot 及 QQ 客户端仍会接触客户端转发的事件，建议在客户端只转发指定群和必要的私聊验证事件，限制本地文件和日志访问。
- AstrBot 启动时可能尝试获取模型目录（`models.dev` 和 `models.opencode.ai`）。启动器通过 Python 审计钩子限制常规 socket 访问为本机，并阻止常规子进程启动，目录下载失败不影响群指令。这不是系统级沙箱，也不约束外部 QQ 客户端。生产需独立检查客户端来源、依赖、运行权限、出站规则，禁止公网映射 OneBot、控制面板或数据库端口。
- 本版不包含自动入群审核、拉群归因、活动榜单或发奖结算。**真实 QQ 及支付流程不能靠以下测试证明可用。**

## 不登录 QQ 的本地回归

```powershell
# Windows 启动器：本机配置、凭据隔离、端口冲突、客户端配置和本地链接
output/astrbot-local/venv/Scripts/python.exe -E -s -B -X utf8 deploy/astrbot/test_windows_local.py -v
# 便携收发、常规模式消息过滤及构建清单。无构建输入时跳过打包清单测试。
output/astrbot-local/venv/Scripts/python.exe -E -s -B -X utf8 deploy/astrbot/test_windows_probe.py -v
# 收发模式：临时目录和配置、保护官方群、机器人与测试人、单次消息和私聊回执
output/astrbot-local/venv/Scripts/python.exe -X utf8 -B deploy/astrbot/test_probe.py -v
# 主动私聊：发送人、来源群、纯文本、私聊回执失败和断线
output/astrbot-local/venv/Scripts/python.exe -E -s -B -X utf8 -m unittest discover -s deploy/astrbot -p 'test_private_pairing.py' -v
# 业务回执：自我 @、并发、延迟、丢失、断线取消与分段提示
output/astrbot-local/venv/Scripts/python.exe -E -s -B -X utf8 -m unittest discover -s deploy/astrbot -p 'test_receipts.py' -v
# 实际启动 AstrBot，使用临时目录和模拟 OneBot 消息，验证离线开关、过滤、签到和重启持久化
output/astrbot-local/venv/Scripts/python.exe -X utf8 -B deploy/astrbot/smoke.py
# 连接模式：真实 AstrBot + 模拟 OneBot + 临时 Go HTTP 服务、内存 SQLite / miniredis、模拟登录用户及邀请数据
$env:QQ_CLUB_TEST_PYTHON = (Resolve-Path 'output/astrbot-local/venv/Scripts/python.exe').Path
Push-Location backend
go test -tags unit -count=1 -run '^Test(QQClub|Checkin)' -v ./internal/checkin ./internal/handler ./internal/config ./internal/server/routes ./internal/server/middleware ./internal/service
Pop-Location
Remove-Item Env:QQ_CLUB_TEST_PYTHON
```

不设置 `QQ_CLUB_TEST_PYTHON` 时 Go 会跳过 AstrBot 跨进程联调，其他测试照常执行。前端测试入口：`frontend/src/views/user/__tests__/QQBindingView.spec.ts`。
