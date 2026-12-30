"""Start the upstream AstrBot CLI in a dedicated, loopback-only Velora profile."""

import argparse
import json
import os
import re
import secrets
import shutil
import sys
import tempfile
from contextlib import ExitStack, chdir
from importlib.metadata import version
from pathlib import Path

from filelock import FileLock

from local_guards import QQ_NUMBER, local_only, no_external_programs

HERE = Path(__file__).resolve().parent
PLUGIN = "astrbot_plugin_velora"
DEFAULT_STATE = Path.home() / ".velora-astrbot"


def backend_configured():
    return any(os.getenv(name) for name in ('QQ_CLUB_BOT_SECRET', 'QQ_CLUB_BACKEND_PORT', 'QQ_CLUB_BACKEND_SOCKET'))


def profile(groups: list[str], port: int, token: str) -> dict:
    return {
        "config_version": 6,
        "disable_metrics": True,
        "disable_builtin_commands": True,
        "admins_id": [],
        "plugin_set": [PLUGIN],
        "wake_prefix": [],
        "log_level": "WARNING",
        "log_file_enable": False,
        "trace_enable": False,
        "dashboard": {"enable": False, "host": "127.0.0.1"},
        "provider_sources": [],
        "provider": [],
        "provider_settings": {
            "enable": False,
            "web_search": False,
            "computer_use_runtime": "none",
            "proactive_capability": {"add_cron_tools": False},
        },
        "provider_ltm_settings": {
            "group_icl_enable": False,
            "group_message_history_enable": False,
            "image_caption": False,
            "active_reply": {"enable": False},
        },
        "t2i": False,
        "t2i_endpoint": "https://disabled.invalid/text2img",  # no remote endpoint discovery
        "platform_settings": {
            "enable_id_white_list": True,
            "id_whitelist": groups,
            "id_whitelist_log": False,
            "wl_ignore_admin_on_group": False,
            "wl_ignore_admin_on_friend": False,
            "ignore_bot_self_message": True,
            "ignore_at_all": True,
            "empty_mention_waiting": False,
            "rate_limit": {"time": 60, "count": 60, "strategy": "discard"},
        },
        "platform": [{
            "type": "aiocqhttp",
            "id": "velora_qq",
            "enable": True,
            "ws_reverse_host": "127.0.0.1",
            "ws_reverse_port": port,
            "ws_reverse_token": token,
        }],
    }


def check_probe(groups: list[str], bot: str, sender: str, root: Path, port: int):
    """Keep the transport check separate from both business and offline profiles."""
    if len(groups) != 1 or not all(QQ_NUMBER.fullmatch(n) for n in (*groups, bot, sender)) or bot == sender:
        raise SystemExit("Use one test group, a dedicated bot QQ ID and a different tester QQ ID.")
    if backend_configured():
        raise SystemExit("The transport check must run without Velora backend credentials or port.")
    if root.is_relative_to(DEFAULT_STATE.resolve()) or port == 6199:
        raise SystemExit("Use a separate test directory and port, not the ordinary AstrBot profile.")
    protected = set()
    if configured := os.getenv("QQ_CLUB_GROUP_ID"):
        protected.add(configured)
    current = DEFAULT_STATE / "data/cmd_config.json"
    if current.exists():
        try:
            cfg = json.loads(current.read_text(encoding="utf-8-sig"))
            allowed = cfg["platform_settings"]["id_whitelist"]
            if not isinstance(allowed, list) or not allowed:
                raise ValueError
            protected.update(str(group) for group in allowed)
            if any(int(p.get("ws_reverse_port", 0)) == port for p in cfg["platform"]):
                raise SystemExit("Choose a test port not used by the ordinary profile.")
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            raise SystemExit("Cannot verify the ordinary AstrBot profile; test stopped.") from None
    if not protected or not all(QQ_NUMBER.fullmatch(g) for g in protected):
        raise SystemExit("Set QQ_CLUB_GROUP_ID to the protected official group before testing.")
    if groups[0] in protected:
        raise SystemExit("The transport check cannot use an official group.")


def prepare(root: Path, groups: list[str], port: int, *, probe=False, initial_token=None):
    marker = root / (".velora-probe" if probe else ".velora-profile")
    other = root / (".velora-profile" if probe else ".velora-probe")
    if other.exists():
        raise SystemExit("Never share an AstrBot profile between a transport check and ordinary use.")
    if (probe or not marker.exists()) and any(p.name != ".start.lock" for p in root.iterdir()):
        raise SystemExit("Use an empty directory, never an existing AstrBot instance.")
    marker.touch()
    (root / ".astrbot").touch()
    data = root / "data"
    for child in ("plugins", "config", "temp"):
        (data / child).mkdir(parents=True, exist_ok=True)
    target = data / "plugins" / PLUGIN
    target.mkdir(exist_ok=True)
    # AstrBot imports installed plugins before applying its event allowlist.
    files = {"metadata.yaml", "main.py", "_conf_schema.json", "velora.py", "onebot.py",
             "probe.py" if probe else "club_gate.py"}
    if any(p != target for p in target.parent.iterdir()) or any(
        p.name not in files | {"__pycache__"} for p in target.iterdir()
    ):
        raise SystemExit("Unexpected plugin files in dedicated AstrBot profile.")
    for name in files:
        shutil.copyfile(HERE / PLUGIN / name, target / name)

    # Only seed the per-feature switches once. Operators can edit them independently.
    switches = data / "config" / f"{PLUGIN}_config.json"
    if not switches.exists():
        schema = json.loads((target / "_conf_schema.json").read_text(encoding="utf-8"))
        initial = {key: item["default"] for key, item in schema.items()}
        switches.write_text(json.dumps(initial, indent=2), encoding="utf-8")

    token_path = root / "onebot.token"
    if initial_token is not None and (probe or token_path.exists() or not re.fullmatch(r'[A-Za-z0-9_-]{32,128}', initial_token)):
        raise SystemExit('A supplied OneBot token requires a fresh, non-probe profile.')
    token = initial_token or secrets.token_urlsafe(32)
    if not probe:
        if not token_path.exists():
            token_path.write_text(token, encoding="ascii")
        token = token_path.read_text(encoding="ascii").strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", token):
        raise SystemExit("Invalid OneBot token file.")
    (data / "cmd_config.json").write_text(json.dumps(profile(groups, port, token)), encoding="utf-8")


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--group", action="append", help="Allowed QQ group; repeat for more groups")
    parser.add_argument("--port", type=int)
    parser.add_argument("--state", type=Path)
    parser.add_argument("--probe", action="store_true", help="Prompt locally for the one-use transport check")
    parser.add_argument("--probe-bot", metavar="QQ", help="Test @mention and private delivery only, for this bot ID")
    parser.add_argument("--probe-sender", metavar="QQ", help="Only accept a transport check from this tester")
    parser.add_argument("--init-only", action="store_true")
    args = parser.parse_args(argv)
    if args.probe:
        if any(x is not None for x in (args.group, args.probe_bot, args.probe_sender, args.state)) or args.init_only:
            parser.error("Use --probe alone to enter test IDs locally")
        if backend_configured():
            parser.error("Use an isolated terminal without Velora credentials or port")
        print("仅启动本机收发测试，不启动 QQ。请勿输入密码、验证码或密钥。")
        if not os.getenv("QQ_CLUB_GROUP_ID"):
            official = input("受保护的官方群号（禁止在此群测试）：").strip()
            if not QQ_NUMBER.fullmatch(official):
                parser.error("A numeric protected group ID is required")
            os.environ["QQ_CLUB_GROUP_ID"] = official
        args.group = [input("独立测试群号：").strip()]
        args.probe_bot = input("专用机器人 QQ 号：").strip()
        args.probe_sender = input("发起测试的另一个 QQ 号：").strip()
    args.probe = args.probe_bot is not None
    if args.probe != (args.probe_sender is not None):
        parser.error("--probe-bot and --probe-sender must be supplied together")
    if args.port is None:
        args.port = 6200 if args.probe else 6199
    if not args.group or not all(QQ_NUMBER.fullmatch(g) for g in args.group):
        parser.error("A numeric QQ group ID is required")
    if not 1024 <= args.port <= 65535:
        parser.error("Invalid port")
    if not args.probe and os.getenv("QQ_CLUB_BOT_ID") and not QQ_NUMBER.fullmatch(os.environ["QQ_CLUB_BOT_ID"]):
        parser.error("QQ_CLUB_BOT_ID must be the numeric bot QQ ID")
    if not args.probe and "QQ_CLUB_TESTER_ID" in os.environ:
        tester, bot = os.environ["QQ_CLUB_TESTER_ID"], os.getenv("QQ_CLUB_BOT_ID")
        if not bot or not QQ_NUMBER.fullmatch(tester) or tester == bot:
            parser.error("QQ_CLUB_TESTER_ID requires a different, explicitly configured bot QQ ID")
    if f"astrbot=={version('astrbot')}" != (HERE / "requirements.txt").read_text().strip():
        parser.error("Install the pinned AstrBot release first")
    if args.probe and (args.init_only or args.state is not None):
        parser.error("The transport check uses a fresh temporary directory; omit --state and --init-only")
    return args


def main():
    args = parse_args()
    probe = args.probe
    os.environ.pop("VELORA_PROBE_BOT", None)
    os.environ.pop("VELORA_PROBE_SENDER", None)
    os.environ.pop("VELORA_PROBE_RECEIVE_ONLY", None)
    if probe:
        os.environ["VELORA_PROBE_BOT"] = args.probe_bot
        os.environ["VELORA_PROBE_SENDER"] = args.probe_sender
        os.environ.pop("ASTRBOT_RELOAD", None)
    elif backend_configured():
        from astrbot_plugin_velora.velora import ClubClient
        ClubClient()  # Validate before AstrBot starts; never silently run an offline bot.
        if len(args.group) != 1:
            raise SystemExit("Use one official group per connected Velora instance")
    os.umask(0o077)
    with ExitStack() as stack:
        if probe:
            root = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="velora-qq-probe-"))).resolve()
            check_probe(args.group, args.probe_bot, args.probe_sender, root, args.port)
        else:
            root = (args.state or DEFAULT_STATE).resolve()
            root.mkdir(mode=0o700, parents=True, exist_ok=True)
        stack.enter_context(FileLock(root / ".start.lock", timeout=0))
        prepare(root, args.group, args.port, probe=probe)
        if probe:
            print("仅测试收发，未连接 Velora。请等候一次性客户端配置，不要使用旧配置。", flush=True)
        else:
            print(f"OneBot v11: ws://127.0.0.1:{args.port}/ws | token file: {root / 'onebot.token'}", flush=True)
        if args.init_only:
            return
        run_cli(root)


def run_cli(root: Path):
    with chdir(root):
        # Never let a machine-wide HTTP proxy relay requests on our behalf.
        os.environ["NO_PROXY"] = os.environ["no_proxy"] = "*"
        os.environ["ASTRBOT_DISABLE_METRICS"] = "1"
        os.environ["ASTRBOT_ROOT"] = str(root)
        sys.addaudithook(no_external_programs)
        sys.addaudithook(local_only)
        from astrbot.cli.__main__ import cli

        cli.main(args=["run"], prog_name="astrbot")


if __name__ == "__main__":
    main()
