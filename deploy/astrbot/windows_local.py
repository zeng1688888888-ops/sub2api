"""Windows local development: launch the project and AstrBot, with an opt-in standalone QQ probe."""

import argparse
import hashlib
import http.client
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from contextlib import ExitStack, contextmanager
from pathlib import Path
from typing import NamedTuple, Protocol

import yaml
from filelock import FileLock, Timeout

import start
from astrbot_plugin_velora.club_gate import ClubGate
from astrbot_plugin_velora.probe import check_client_dir, client_config, write_client_files
from local_guards import QQ_NUMBER

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BACKEND, FRONTEND = ROOT / "backend", ROOT / "frontend"
WORK = ROOT / "output/astrbot-local/windows"
SERVER = WORK.parent / "velora-qq-server.exe"
HOST = "127.0.0.1"


class Ports(NamedTuple):
    api: int = 3000
    web: int = 8080
    ws: int = 6210
    cache: int = 16379


DEFAULT_PORTS = Ports()
API, WEB, WS, CACHE = DEFAULT_PORTS


def temporary_ports():
    # Keep all four sockets bound during selection so the OS cannot reuse a port.
    with ExitStack() as stack:
        ports = []
        while len(ports) < len(DEFAULT_PORTS):
            sock = stack.enter_context(socket.socket())
            sock.bind((HOST, 0))
            port = sock.getsockname()[1]
            if port not in DEFAULT_PORTS and port >= 1024:
                ports.append(port)
        return Ports(*ports)


def service_env():
    # Do not pass the caller's DB, proxy, plugin, runtime flags or API credentials to children.
    keep = {"SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "PATH", "PATHEXT", "TEMP", "TMP",
            "APPDATA", "LOCALAPPDATA", "PROGRAMDATA", "PROGRAMFILES", "PROGRAMFILES(X86)",
            "USERPROFILE", "USERNAME", "HOMEDRIVE", "HOMEPATH", "NUMBER_OF_PROCESSORS", "OS"}
    return {k: v for k, v in os.environ.items() if k.upper() in keep}


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        raise SystemExit(f"无法读取本机 JSON 配置，请检查格式和权限：{path}") from None


def settings(work, name="qq.local.json"):
    path = work / name
    if not path.is_file():
        raise SystemExit(f"请先填写本机专用配置：{path}，见 deploy/astrbot/README.md。")
    cfg = read_json(path)
    if not isinstance(cfg, dict) or not all(isinstance(cfg.get(k), str) and QQ_NUMBER.fullmatch(cfg[k])
                                           for k in ("group", "bot")):
        raise SystemExit("group 和 bot 必须是 5–12 位数字字符串。")
    if "test_sender" in cfg and (not isinstance(cfg["test_sender"], str) or not QQ_NUMBER.fullmatch(cfg["test_sender"])
                                 or cfg["test_sender"] == cfg["bot"]):
        raise SystemExit("test_sender 必须是不同于机器人账号的 5–12 位 QQ 号字符串。")
    return cfg


def redis_binary(cfg):
    exe, digest = cfg.get("redis_exe"), cfg.get("redis_sha256")
    if not isinstance(exe, str) or not isinstance(digest, str) or not re.fullmatch(r"[a-fA-F0-9]{64}", digest):
        raise SystemExit("请在 qq.local.json 中填写 redis_exe 和 redis_sha256。")
    path = Path(exe)
    if not path.is_absolute() or path.drive.startswith("\\\\") or path.name.lower() != "redis-server.exe":
        raise SystemExit("redis_exe 必须指向本机 redis-server.exe 的绝对路径。")
    try:
        with path.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() == digest.lower():
                return path
    except OSError:
        pass
    raise SystemExit("本机 Redis 路径或校验值不匹配，未启动。")


def user_workspace(base):
    # On Windows os.getlogin() uses the process identity. USERNAME and USERPROFILE
    # may be inherited from another account, including under a build sandbox.
    login = os.getlogin().casefold()
    tag = hashlib.sha256(login.encode("utf-8")).hexdigest()[:16]
    work = base / f"user-{tag}"
    work.mkdir(mode=0o700, exist_ok=True)
    return work


def bot_workspace(base, bot, *, existing_only=False):
    # Preserve an existing single-account profile only for its original bot. A switch must not
    # move the export, share an AstrBot token, or require stopping the previous launcher.
    if not isinstance(bot, str) or not QQ_NUMBER.fullmatch(bot):
        raise SystemExit("机器人 QQ 号格式不正确。")
    root = user_workspace(base)
    scoped = root / ("bot-" + hashlib.sha256(bot.encode("ascii")).hexdigest()[:16])
    if scoped.is_symlink() or scoped.is_junction() or scoped.resolve().parent != root.resolve():
        raise SystemExit("机器人配置目录不能是链接。")
    if not scoped.exists():
        if (root / "client" / f"onebot11_{bot}.json").is_file():
            return root
        if existing_only:
            # A failed inspection must not create a directory that masks the original export.
            raise SystemExit("未找到当前机器人的专用配置，请先运行 start-qq-local.cmd --init-only。")
        scoped.mkdir(mode=0o700, exist_ok=True)
    return scoped


def prepare_client(work, cfg, *, existing_only=False, ws_port=WS):
    # Never touch the default profile or merge networks from an existing QQ client.
    state = work / "profile"
    path = work / "client" / f"onebot11_{cfg['bot']}.json"
    with FileLock(work / ".client.lock", timeout=0), ExitStack() as stack:
        if existing_only:
            # A running AstrBot owns .start.lock. Only validate its existing export
            # and add missing non-secret controls, never rewrite the live profile.
            if not (state / ".velora-profile").is_file() or not path.is_file():
                raise SystemExit("未找到当前用户的专用配置，请先运行 start-qq-local.cmd --init-only。")
        else:
            state.mkdir(mode=0o700, exist_ok=True)
            stack.enter_context(FileLock(state / ".start.lock", timeout=0))
            path.parent.mkdir(mode=0o700, exist_ok=True)
            check_client_dir(path)
            start.prepare(state, [cfg["group"]], ws_port)
        try:
            token = (state / "onebot.token").read_text(encoding="ascii").strip()
        except (OSError, UnicodeError):
            raise SystemExit("无法核对本机 OneBot 实例，未导出配置。") from None
        if not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", token):
            raise SystemExit("本机 OneBot 凭据格式无效，未导出配置。")
        config = client_config(ws_port, token)
        config["network"]["websocketClients"][0]["name"] = "velora-windows-local"
        write_client_files(path, config, existing_only=existing_only)
    return path


def check_database(data):
    if not (data / ".installed").is_file():
        raise SystemExit("请先完成本地项目初始化。本启动器不会运行安装向导。")
    try:
        db = yaml.safe_load((data / "config.yaml").read_text(encoding="utf-8-sig"))["database"]
        if db.get("host") not in (HOST, "localhost"):
            raise SystemExit("只允许本机 PostgreSQL，未启动。")
        port = int(str(db.get("port", 5432)))
        if not 1 <= port <= 65535:
            raise ValueError
    except (OSError, KeyError, TypeError, AttributeError, ValueError, yaml.YAMLError):
        raise SystemExit("无法验证本机 backend/config.yaml 中的数据库配置。") from None
    if not listening(port):
        raise SystemExit(f"本机 PostgreSQL 未就绪，请先启动 {HOST}:{port}。")
    return port


def listening(port):
    with socket.socket() as sock:
        sock.settimeout(0.3)
        return sock.connect_ex((HOST, port)) == 0


def public_ready(port):
    conn = http.client.HTTPConnection(HOST, port, timeout=2)
    try:
        conn.request("GET", "/api/v1/settings/public")
        response = conn.getresponse()
        if response.status != 200:
            return False
        body = json.load(response)
        data = body.get("data") if isinstance(body, dict) and body.get("code") == 0 else None
        return isinstance(data, dict) and data.get("qq_club_enabled") is True
    except (OSError, ValueError, http.client.HTTPException):
        return False
    finally:
        conn.close()


def build_server(target=SERVER, *, checkpoint=None, on_spawn=None):
    go = shutil.which("go")
    if not go:
        raise SystemExit("未找到 Go。请使用项目开发环境。")
    print("正在用本机 Go 缓存编译后端…", flush=True)
    cache = {k: v for k, v in os.environ.items() if k.upper() in {"GOPATH", "GOCACHE", "GOMODCACHE", "GOROOT"}}
    command = [go, "build", "-mod=readonly", "-o", target, "./cmd/server"]
    env = {**service_env(), **cache, "GOPROXY": "off"}
    if checkpoint is None:
        subprocess.run(command, cwd=BACKEND, env=env, check=True)
        return
    # The desktop window must remain stoppable during a long build.
    checkpoint()
    with subprocess.Popen(command, cwd=BACKEND, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW) as proc:
        try:
            if on_spawn:
                on_spawn(proc)
            while proc.poll() is None:
                checkpoint()
                time.sleep(0.2)
            if proc.returncode:
                raise SystemExit("后端编译失败，请在终端运行 --check 检查本机 Go 环境。")
        finally:
            stop(proc)


def check_ports(ports):
    for port in ports:
        with socket.socket() as sock:
            try:
                sock.bind((HOST, port))
            except OSError:
                raise SystemExit(f"本机端口 {port} 已占用或不可用，未接管其他进程。") from None


class WebRestart(Protocol):
    def __call__(self, rebuild: Callable[[Path], None] | None = None) -> None: ...


class Services(NamedTuple):
    processes: dict
    restart_web: WebRestart


def start_services(stack, work, cfg, data, *, ports=DEFAULT_PORTS, server=SERVER):
    return managed_services(stack, work, cfg, data, ports=ports, server=server).processes


def service_launcher(stack, work, processes, *, checkpoint=None, on_spawn=None):
    """Own only children launched by this stack. Never adopt a process by port."""
    env = service_env()

    def launch(name, command, cwd, additions, port, stdin=None, *, owner=stack):
        if checkpoint:
            checkpoint()
        log = owner.enter_context((work / f"{name}.log").open("wb"))
        proc = subprocess.Popen(command, cwd=cwd, env={**env, **additions}, stdout=log, stderr=subprocess.STDOUT,
                                stdin=subprocess.PIPE if stdin else subprocess.DEVNULL,
                                creationflags=subprocess.CREATE_NO_WINDOW if on_spawn else 0)
        processes[name] = proc
        owner.callback(processes.pop, name, None)
        owner.callback(stop, proc)
        if on_spawn:
            on_spawn(proc)
        if stdin:
            with proc.stdin:
                proc.stdin.write(stdin.encode("ascii"))
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            if checkpoint:
                checkpoint()
            check_processes(processes, work)
            if (listening(port) and (name not in ("frontend", "backend") or public_ready(port))
                    and (name != "astrbot" or ClubGate.READY.encode() in Path(log.name).read_bytes().splitlines())):
                print(f"{name} 已就绪：{HOST}:{port}", flush=True)
                return
            time.sleep(0.25)
        raise SystemExit(f"{name} 未就绪，请查阅 {log.name}。")

    return launch


def launch_astrbot(launch, work, cfg, *, secret, ws_port, api_port, local_web_port=None):
    # The bot uses a dedicated interface key, never database, cache or site credentials.
    env = {"QQ_CLUB_GROUP_ID": cfg["group"], "QQ_CLUB_BOT_ID": cfg["bot"],
           "QQ_CLUB_BOT_SECRET": secret, "QQ_CLUB_BACKEND_PORT": str(api_port)}
    if tester := cfg.get("test_sender"):
        env["QQ_CLUB_TESTER_ID"] = tester
    if local_web_port is not None:
        env["QQ_CLUB_LOCAL_WEB_PORT"] = str(local_web_port)
    launch("astrbot", [sys.executable, "-E", "-s", "-B", "-X", "utf8", HERE / "start.py", "--group", cfg["group"],
                       "--port", str(ws_port), "--state", work / "profile"], HERE, env, ws_port)


def managed_services(stack, work, cfg, data, *, ports=DEFAULT_PORTS, server=SERVER,
                     checkpoint=None, on_spawn=None, web_pairing=True):
    pg_port = check_database(data)
    vite = FRONTEND / "node_modules/vite/bin/vite.js"
    node = shutil.which("node")
    if not node or not vite.is_file():
        raise SystemExit("请先安装本机 Node 和项目的 frontend 依赖。")
    check_ports(ports)
    processes = {}
    launch = service_launcher(stack, work, processes, checkpoint=checkpoint, on_spawn=on_spawn)

    # Use an isolated, password-protected, non-persistent cache. No existing Redis dump or script.
    redis = redis_binary(cfg)
    password = secrets.token_urlsafe(32)
    temp = stack.enter_context(tempfile.TemporaryDirectory(dir=work, prefix="cache-"))
    launch("redis", [redis, "-"], temp, {}, ports.cache,
           f'bind {HOST}\nport {ports.cache}\nrequirepass {password}\nsave ""\nappendonly no\nprotected-mode yes\n')
    shared = {"QQ_CLUB_GROUP_ID": cfg["group"], "QQ_CLUB_BOT_SECRET": secrets.token_urlsafe(32)}
    # The restricted Docker lab forwards group commands only. Do not offer a
    # verification channel on that temporary website which the lab will drop.
    bot = {"QQ_CLUB_BOT_ID": cfg["bot"]}
    # Redis, AstrBot and the per-run signing key survive a website restart.
    web = stack.enter_context(ExitStack())

    def start_web(binary):
        launch("backend", [binary], data, {
            **shared, **(bot if web_pairing else {}), "CONFIG_FILE": str(data / "config.yaml"), "DATA_DIR": str(data),
            "SERVER_HOST": HOST, "SERVER_PORT": str(ports.api), "SERVER_FRONTEND_URL": f"http://{HOST}:{ports.web}",
            "DATABASE_HOST": HOST, "DATABASE_PORT": str(pg_port), "REDIS_HOST": HOST, "REDIS_PORT": str(ports.cache),
            "REDIS_PASSWORD": password, "REDIS_USERNAME": "default", "REDIS_ENABLE_TLS": "false", "REDIS_DB": "0",
            "REDIS_MIN_IDLE_CONNS": "2", "TOKEN_REFRESH_ENABLED": "false",
            # Viper ignores empty strings, while the pricing loader trims whitespace to disable remote sync.
            "PRICING_REMOTE_URL": " ", "PRICING_HASH_URL": " ",
            "OPS_CLEANUP_ENABLED": "false", "USAGE_CLEANUP_ENABLED": "false",
        }, ports.api, owner=web)
        vite_cmd = [node, vite, "--host", HOST, "--port", str(ports.web), "--strictPort"]
        if ports != DEFAULT_PORTS:
            # Reuse the real dev proxy and plugins without touching a running Vite's dependency cache.
            wrapper = work / "vite.config.mjs"
            project = json.dumps((FRONTEND / "vite.config.ts").as_posix())
            cache = json.dumps((work / "vite-cache").as_posix())
            wrapper.write_text(f'import project from {project};\n'
                               f'export default async env => ({{...await project(env), cacheDir: {cache}}});\n',
                               encoding="utf-8")
            vite_cmd.extend(["--config", wrapper])
        launch("frontend", vite_cmd, FRONTEND,
               {"VITE_DEV_PROXY_TARGET": f"http://{HOST}:{ports.api}", "VITE_API_BASE_URL": "/api/v1"}, ports.web, owner=web)

    # Windows locks the running exe. Alternate between two files in this run's
    # private directory, keeping the last working build for a plain restart.
    spare = server.with_name(f"{server.stem}-next{server.suffix}")

    def restart_web(rebuild=None):
        nonlocal server, spare
        if rebuild is not None:
            rebuild(spare)
            if not spare.is_file():
                raise SystemExit("未生成新的后端程序，未重启网站。")
        if check_database(data) != pg_port:
            raise SystemExit("本机数据库端口已改变，请停止后重新启动。")
        web.close()
        check_ports((ports.api, ports.web))
        try:
            start_web(spare if rebuild is not None else server)
        except BaseException:
            web.close()
            raise
        if rebuild is not None:
            server, spare = spare, server

    start_web(server)
    launch_astrbot(launch, work, cfg, secret=shared["QQ_CLUB_BOT_SECRET"], ws_port=ports.ws,
                   api_port=ports.api, local_web_port=ports.web)
    return Services(processes, restart_web)


def check_processes(processes, work):
    for name, proc in processes.items():
        if proc.poll() is not None:
            path = work / (name + ".log")
            if name == "backend":
                # Only surface a recognized migration filename, never the raw backend log.
                try:
                    with path.open("rb") as log:
                        log.seek(max(0, path.stat().st_size - 8192))
                        match = re.search(rb"migration ([0-9][A-Za-z0-9_-]{1,180}\.sql) checksum mismatch", log.read())
                except OSError:
                    match = None
                if match:
                    raise SystemExit(f"后端启动失败：数据库迁移 {match[1].decode('ascii')} 与历史校验值不一致。"
                                     f"请保留原数据库和迁移记录，详见 {path}。")
            raise SystemExit(f"{name} 已退出，请查阅 {path}。")


def connection_updates(log):
    # Never mirror arbitrary log lines, message contents, credentials or exception details.
    messages = {ClubGate.CONNECTED.encode(): "OneBot 客户端已连接，仍需在 QQ 里确认收发。",
                ClubGate.DISCONNECTED.encode(): "OneBot 客户端已断开，等待重新连接。",
                ClubGate.PAIR_RECEIVED.encode(): ClubGate.PAIR_RECEIVED,
                ClubGate.PAIR_LINKED.encode(): ClubGate.PAIR_LINKED,
                ClubGate.PAIR_FAILED.encode(): ClubGate.PAIR_FAILED}
    for line in log:
        if message := messages.get(line.rstrip(b"\r\n")):
            print(message, flush=True)


def stop(proc):
    if proc.poll() is None:
        proc.terminate()
    proc.wait(timeout=10)


@contextmanager
def disposable_stack(cfg, parent, *, web_pairing=True):
    from verify_windows import fixture

    with fixture(parent, BACKEND, service_env()) as (work, data, seed), ExitStack() as stack:
        server = work / SERVER.name
        build_server(server)
        ports = temporary_ports()
        client = prepare_client(work, cfg, ws_port=ports.ws)
        services = managed_services(stack, work, cfg, data, ports=ports, server=server, web_pairing=web_pairing)
        toggle_checkin = seed()  # Only after the backend has migrated the new, empty database.
        yield ports, read_json(client), services, toggle_checkin
        check_processes(services.processes, work)


def check_stack(cfg, parent):
    import asyncio
    from smoke import USER
    from verify_windows import exercise, exercise_without_bot

    if not __debug__:
        raise SystemExit("自检依赖断言，请勿使用 Python 优化模式。")
    print("正在自检：使用独立的临时数据库和模拟 QQ，不登录或发送真实消息。", flush=True)
    # Exercise the same tester allowlist without depending on any actual tester account.
    cfg = cfg | {"test_sender": str(USER + 1 if int(cfg["bot"]) == USER else USER)}
    with disposable_stack(cfg, parent) as (ports, client, services, toggle_checkin):
        base = f"http://{HOST}:{ports.web}"
        asyncio.run(exercise(cfg, client, base, f"ws://{HOST}:{ports.ws}/ws",
                             restart_web=lambda: services.restart_web(build_server), toggle_checkin=toggle_checkin))
        # This handle belongs exclusively to the temporary fixture, never a live bot.
        stop(services.processes.pop("astrbot"))
        asyncio.run(exercise_without_bot(base))
    print("自检通过：模拟群指令、网站绑定、签到、余额私聊、邀请与解绑。临时服务已停止。", flush=True)


def prompt_test_ids(cfg, *, lab):
    from windows_probe import check_ids

    sender = cfg.get("test_sender")
    approval = None
    if not lab and sender:
        print(f"机器人 {cfg['bot']}，仅测试人 {sender}。群 {cfg['group']} 是受保护的配置群。\n"
              "默认使用独立测试群。在配置群验收会向群内公开发送一条固定回复，另有一条私聊。")
        group = input("输入测试群号（回车取消）：").strip()
        if group == cfg["group"]:
            phrase = f"PROBE {group}"
            if not sys.stdin.isatty() or input(f"仅本次收发，不接网站。确认请输入 {phrase}：").strip() != phrase:
                raise SystemExit("未确认在配置群中进行单次收发，已取消。")
            approval = (group, cfg["bot"], sender)
    else:
        group = input("独立测试群号：").strip()
    if not group:
        raise SystemExit("未指定测试群，已取消。")
    ids = (cfg["group"], group, cfg["bot"], sender or input("另一位测试人的 QQ 号：").strip())
    try:
        check_ids(*ids, confirmed_probe=approval)
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    return ids, approval


def napcat_session(cfg, parent, *, offline, lab, guard_check=False):
    import asyncio
    import logging
    from docker_onebot import DockerPipe, FAKE_IDS
    from onebot_guard import check_guard, destinations
    from onebot_lab import lab_session
    from windows_probe import run_once

    logging.getLogger("websockets").setLevel(logging.CRITICAL + 1)
    with tempfile.TemporaryDirectory(dir=parent, prefix="docker-cli-") as temp:
        pipe = DockerPipe(temp, service_env(), offline=offline or guard_check)
        pipe.preflight(cfg.get("onebot_image_id"), cfg.get("onebot_network_id"))
        if guard_check or not offline:
            pipe.check_guard_image(WORK / "onebot-guard.id")
        if guard_check:
            asyncio.run(check_guard(pipe))
            return
        if offline:
            ids, approval = FAKE_IDS, None
            print("断网自检：使用临时容器和模拟账号，不运行 NapCat、不连接 QQ。", flush=True)
        else:
            pipe.pins = destinations(cfg.get("onebot_egress"))
            print("请先核验专用客户端来源、授权和网络出站限制。不会启动 QQ、加载旧包或连接开发库。")
            if lab:
                print("只在上一步的两条消息均已在 QQ 实收后继续。")
            if input("已完成上述检查请输入 YES，其他输入退出：").strip() != "YES":
                raise SystemExit("未确认，已取消。")
            ids, approval = prompt_test_ids(cfg, lab=lab)
        if not lab or offline:
            if not offline:
                print(f"连接后仅允许 QQ {ids[3]} 在群 {ids[1]} 真正 @机器人 {ids[2]} 并发送「联调」一次。", flush=True)
            private, public = asyncio.run(run_once(*ids, transport=pipe, confirmed_probe=approval))
            if not (private and public):
                raise SystemExit("未取得私聊和群回复两项成功回执，请核对实收。未启动网站联调。")
            if not offline:
                print("已收到两项客户端回执。请分别核对 QQ 私聊和测试群实收；临时通道已关闭。")
                return
            print("通过：断网容器 → Windows 单次联调、固定私聊和群回复。", flush=True)
        lab_cfg = cfg | {"group": ids[1], "bot": ids[2], "test_sender": ids[3]}
        with disposable_stack(lab_cfg, parent, web_pairing=False) as (ports, client, _, _):
            if not offline:
                print(f"临时网站：http://{HOST}:{ports.web}/register ，请注册临时普通用户，勿使用真实密码。\n"
                      f"绑定页：http://{HOST}:{ports.web}/qq-binding ，断开后临时数据将清除。", flush=True)
            endpoint, = client["network"]["websocketClients"]
            asyncio.run(lab_session(ids, pipe, ports.ws, endpoint["token"], offline=offline))
    print("通过：断网容器 → 临时 AstrBot → 网站取码，核对私聊和群回执。未连接真实 QQ。" if offline else
          "临时网站联调已结束，收到客户端回执。请以 QQ 实收和网站显示为准。")


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--init-only", action="store_true", help="initialize local AstrBot and NapCat configuration only")
    mode.add_argument("--napcat-config", action="store_true", help="validate an existing export and add only NapCat controls")
    mode.add_argument("--napcat-node", action="store_true", help="run the pinned Windows NapCat Node client and AstrBot for one QQ check")
    mode.add_argument("--napcat-direct", action="store_true", help="native AstrBot receiver for a separate local OneBot client")
    mode.add_argument("--napcat-check", action="store_true", help="exercise the Docker pipe without QQ or external networking")
    mode.add_argument("--napcat-guard-check", action="store_true", help="test packet filtering on a disposable internal bridge")
    mode.add_argument("--napcat-probe", action="store_true", help="one receipt check with an independently verified client")
    mode.add_argument("--napcat-lab", action="store_true", help="one tester and a disposable website, never the development DB")
    mode.add_argument("--check", action="store_true", help="check the stack with a temporary database and simulated QQ")
    parser.add_argument("--require-reply", action="store_true",
                        help="with --napcat-node, cancel before QR login unless the operator confirms replies in the terminal")
    args = parser.parse_args()
    if args.require_reply and not args.napcat_node:
        parser.error("--require-reply 仅可与 --napcat-node 一起使用。")
    cfg = settings(WORK)
    if args.napcat_direct or args.napcat_node:
        from windows_direct import run
        from windows_napcat import BotAccountMismatch

        work = user_workspace(WORK)
        try:
            with FileLock(work / ".napcat.lock", timeout=0):
                outcome = run(cfg, work, launch_node=args.napcat_node, require_reply=args.require_reply)
        except BotAccountMismatch as err:
            # The probe and its temporary login must be gone before a blocking dialog.
            from tkinter import messagebox

            print(err, flush=True)
            messagebox.showerror("Velora · 本次联调已停止", str(err))
            raise SystemExit(1) from None
        if args.napcat_node and outcome:
            from tkinter import messagebox

            messagebox.showinfo("Velora · 本次联调已停止", outcome)
        return
    if args.napcat_check or args.napcat_probe or args.napcat_lab or args.napcat_guard_check:
        work = user_workspace(WORK)
        with FileLock(work / ".napcat.lock", timeout=0):
            napcat_session(cfg, work, offline=args.napcat_check, lab=args.napcat_lab, guard_check=args.napcat_guard_check)
        return
    if args.napcat_config or args.init_only:
        # prepare_client holds the per-account file and profile locks. No shared ports or binaries here.
        work = bot_workspace(WORK, cfg["bot"], existing_only=args.napcat_config)
        client = prepare_client(work, cfg, existing_only=args.napcat_config)
        print(f"本机导出目录（勿分享）：{client.parent}\n"
              f"已核对 {client.name}、WebUI、内置插件和数据包扩展关闭配置。未安装或启动 NapCat。")
        return
    if args.check:
        work = user_workspace(WORK)
        with FileLock(work / ".check.lock", timeout=0):
            check_stack(cfg, work)
        return
    with FileLock(WORK / ".launcher.lock", timeout=0), ExitStack() as stack:
        work = bot_workspace(WORK, cfg["bot"])
        client = prepare_client(work, cfg)
        print(f"仅本机使用，勿分享配置：{client.parent}\n"
              f"已生成或核对 {client.name}、webui.json、plugins.json、napcat.json。未安装或启动 NapCat。", flush=True)
        if cfg.get("test_sender"):
            print(f"测试限制已启用：仅响应 QQ {cfg['test_sender']}。", flush=True)
        print("将使用本机 backend/config.yaml 指定的开发库，后端会按项目流程执行数据库迁移。", flush=True)
        build_server()
        processes = start_services(stack, work, cfg, BACKEND)
        print(f"普通用户登录：http://{HOST}:{WEB}/qq-binding\n"
              f"绑定指令请私聊机器人 {cfg['bot']}，群内互动请在群 {cfg['group']} 中 @机器人。\n"
              f"等待 OneBot 客户端连接 ws://{HOST}:{WS}/ws，本程序不会启动 QQ 或 NapCat。\n"
              "请保留此窗口，按 Ctrl+C 停止本次服务。", flush=True)
        log = stack.enter_context((work / "astrbot.log").open("rb"))
        while True:
            check_processes(processes, work)
            connection_updates(log)
            time.sleep(1)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("已停止本次本地服务。")
    except EOFError:
        raise SystemExit("未确认，已取消。") from None
    except Timeout:
        raise SystemExit("本机 QQ 项目或机器人实例已在运行。") from None
    except TimeoutError:
        raise SystemExit("本次连接已超时，未确认 QQ 收发。") from None
    except ConnectionError as err:
        raise SystemExit(str(err)) from None
    except PermissionError as err:
        raise SystemExit(f"当前 Windows 账户无权访问：{err.filename or WORK}。请确认项目目录可写，不要放宽配置权限。") from None
    except subprocess.CalledProcessError as err:
        raise SystemExit(f"{Path(err.cmd[0]).name} 运行失败，退出码 {err.returncode}。") from None
