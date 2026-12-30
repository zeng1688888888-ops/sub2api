"""Short-lived nftables policy exclusively inside the disposable relay's network namespace."""

import asyncio
import ipaddress
import json
import re
import secrets
import socket
import subprocess

from astrbot_plugin_velora.probe import WINDOW

ID = re.compile(r"[0-9a-f]{64}")
HOST = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+qq\.com")


def destinations(raw):
    """No wildcards, arbitrary Docker arguments, subnets, LAN addresses or implicit DNS."""
    if not isinstance(raw, list) or not 1 <= len(raw) <= 32:
        raise SystemExit("请先核准 onebot_egress 中的 QQ 目标，未配置时不开放外网。")
    result = []
    for item in raw:
        try:
            host, address, port = item["host"], item["ip"], item["port"]
            ip = ipaddress.IPv4Address(address)
            if (len(item) != 3 or not isinstance(host, str) or len(host) > 253 or not HOST.fullmatch(host)
                    or address != str(ip) or not ip.is_global or ip.is_multicast or ip.is_reserved
                    or type(port) is not int or not 1 <= port <= 65535 or port in (53, 853)):
                raise ValueError
        except (KeyError, TypeError, ValueError):
            raise SystemExit("onebot_egress 每项需为核准的 qq.com 子域名 host、固定公网 IPv4 ip 和 TCP 端口 port。") from None
        result.append((host, address, port))
    return sorted(set(result))


def verify_dns(pins):
    # Host DNS may veto a stale pin, never expand the list or authorize a new address.
    for host in sorted({name for name, _, _ in pins}):
        try:
            found = {a[4][0] for a in socket.getaddrinfo(host + ".", None, socket.AF_INET, socket.SOCK_STREAM)}
        except OSError:
            found = set()
        if not all(ip in found for name, ip, _ in pins if name == host):
            raise ConnectionError(f"{host} 的解析与核准地址不符。请重新核验，不自动放行新地址。")


def rules(port, peers, ttl):
    # Run before Docker's OUTPUT DNAT. 127.0.0.11 is NOT the local OneBot endpoint.
    if not peers or type(ttl) is not int or not 1 <= ttl <= WINDOW or type(port) is not int or not 1024 <= port <= 65535:
        raise ValueError("Invalid guard settings")
    allowed = []
    for address, tcp in sorted(set(peers)):
        if type(tcp) is not int or not 1 <= tcp <= 65535:
            raise ValueError("Invalid TCP port")
        allowed.append(f"{ipaddress.IPv4Address(address)} . {tcp}")
    # Never flush the system ruleset. Exclusive creation fails if this namespace was already used.
    return f"""create table inet velora_qq
table inet velora_qq {{
 set peers {{
  type ipv4_addr . inet_service
  flags timeout
  timeout {ttl}s
  elements = {{ {', '.join(allowed)} }}
 }}
 chain outgoing {{
  type filter hook output priority -150; policy drop;
  oifname "lo" ip saddr 127.0.0.1 ip daddr 127.0.0.1 tcp dport {port} accept
  oifname "lo" ip saddr 127.0.0.1 ip daddr 127.0.0.1 tcp sport {port} ct state established accept
  ip daddr . tcp dport @peers counter accept
  counter drop
 }}
 chain incoming {{
  type filter hook input priority -10; policy drop;
  iifname "lo" ip saddr 127.0.0.1 ip daddr 127.0.0.1 accept
  ct state established ip saddr . tcp sport @peers accept
 }}
}}
""".encode("ascii")


def expected_rules(port):
    """Compare kernel expressions, not just the number of rules or the chain policies."""
    def field(protocol, name):
        return {"payload": {"protocol": protocol, "field": name}}

    def match(left, right, op="=="):
        return {"match": {"op": op, "left": left, "right": right}}

    def loopback(direction):
        return [match({"meta": {"key": direction}}, "lo"), match(field("ip", "saddr"), "127.0.0.1"),
                match(field("ip", "daddr"), "127.0.0.1")]

    def endpoint(direction):
        pair = [field("ip", direction + "addr"), field("tcp", direction + "port")]
        return match({"concat": pair}, "@peers")

    established = match({"ct": {"key": "state"}}, 2, "in")  # numeric conntrack ESTABLISHED
    accept = {"accept": None}
    return {
        "outgoing": [[*loopback("oifname"), match(field("tcp", "dport"), port), accept],
                     [*loopback("oifname"), match(field("tcp", "sport"), port), established, accept],
                     [endpoint("d"), accept], [{"drop": None}]],
        "incoming": [[*loopback("iifname"), accept], [established, endpoint("s"), accept]],
    }


def installed(raw, peers, ttl, port):
    try:
        entries = json.loads(raw)["nftables"]
        chains = {(c["name"], c["family"], c["hook"], c["prio"], c["policy"]) for e in entries if (c := e.get("chain"))}
        targets, = [e["set"] for e in entries if "set" in e]
        actual = {tuple(el["elem"]["val"]["concat"]) for el in targets["elem"] if 0 < el["elem"]["expires"] <= ttl}
        body = {"outgoing": [], "incoming": []}
        for e in entries:
            if rule := e.get("rule"):
                body[rule["chain"]].append([x for x in rule["expr"] if set(x) != {"counter"}])
        return (chains == {("outgoing", "inet", "output", -150, "drop"), ("incoming", "inet", "input", -10, "drop")}
                and targets["name"] == "peers" and targets["timeout"] == ttl and len(targets["elem"]) == len(actual)
                and bool(actual) and actual == set(peers) and body == expected_rules(port))
    except (ValueError, TypeError, AttributeError, KeyError):
        return False


def protect(pipe, name, network, port, peers, ttl=WINDOW):
    # Never accept a network mode, script or Docker arguments from the client.
    if not ID.fullmatch(network) or not re.fullmatch(r"velora-qq-[0-9a-f]{16}", name):
        raise ConnectionError("拒绝在非本次专用网桥上设置规则。")
    fmt = ('{{.Id}} {{.Image}} {{.HostConfig.Privileged}} {{len .NetworkSettings.Networks}} '
           '{{range .NetworkSettings.Networks}}{{.NetworkID}}{{end}}')
    info = pipe.read("container", "inspect", "--format", fmt, name).strip().split()
    if (len(info) != 5 or not re.fullmatch(rb"[0-9a-f]{64}", info[0])
            or info[1:] != [pipe.node_image.encode(), b"false", b"1", network.encode()]):
        raise ConnectionError("未核实中转容器的独立网络，未执行防火墙助手。")
    relay = info[0].decode("ascii")
    # Only this short-lived helper receives NET_ADMIN, inside the relay namespace. No mounts or client data.
    args = [*pipe.cli, "run", "--rm", "-i", "--pull=never", "--network=container:" + relay,
            "--read-only", "--cap-drop=ALL", "--cap-add=NET_ADMIN", "--security-opt=no-new-privileges:true",
            "--pids-limit=8", "--memory=32m", "--cpus=0.5", "--log-driver=none", "--entrypoint=/bin/sh",
            pipe.guard_image, "-ec", "nft -f - && nft -nj list table inet velora_qq"]
    try:
        output = subprocess.run(args, cwd=pipe.directory, env=pipe.env, check=True, timeout=12,
                                input=rules(port, peers, ttl), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout
    except (OSError, subprocess.SubprocessError):
        raise ConnectionError("未能安装临时出站规则，禁止继续接入。") from None
    if not installed(output, peers, ttl, port):
        raise ConnectionError("出站规则回读不匹配，禁止继续接入。")
    return relay


async def check_guard(pipe):
    """Use a controlled two-port destination on an internal bridge, never a QQ or LAN target."""
    name = "velora-qq-" + secrets.token_hex(8)
    raw = pipe.read("network", "create", "--internal", "--driver=bridge", name).strip()
    if not re.fullmatch(rb"[0-9a-f]{64}", raw):
        raise ConnectionError("未能创建临时内部测试网络。")
    network = raw.decode("ascii")
    try:
        if pipe.read("network", "inspect", "--format", "{{.Internal}} {{.Driver}}", network).strip() != b"true bridge":
            raise ConnectionError("测试网络未隔离。")
        async with pipe.node(name + "-sink", network, "onebot_guard_check.cjs", "listen") as sink:
            if await asyncio.wait_for(sink.stdout.readline(), 10) != b"READY\n":
                raise ConnectionError("临时防火墙测试服务未就绪。")
            raw = pipe.read("container", "inspect", "--format", "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}",
                            name + "-sink").strip()
            try:
                address = ipaddress.IPv4Address(raw.decode("ascii"))
                if not address.is_private or address.is_loopback or address.is_unspecified:
                    raise ValueError
            except ValueError:
                raise ConnectionError("未取得内部网络的临时测试地址。") from None
            await exercise_guard(pipe, network, name, str(address), sink)
    finally:
        # Never remove another network by a reusable name, even on cancellation.
        if not pipe.read("network", "rm", network).strip():
            print(f"本次临时内部网络未自动清理，请检查：{network}", flush=True)
    print("通过：固定主机映射、指定 TCP 端口可达、同地址其他端口被阻断、允许项到期失效、回环中转双向收发。未连接 QQ。")


async def exercise_guard(pipe, network, name, address, sink):
    pins = [("peer.invalid", address, 53122)]  # local test endpoint only, not a real QQ allowlist
    async with pipe.node(name, network, "onebot_pipe.cjs", "53121", pins=pins) as relay:
        if await asyncio.wait_for(relay.stdout.readline(), 10) != b"READY\n":
            raise ConnectionError("临时防火墙中转未就绪。")
        rid = await asyncio.to_thread(protect, pipe, name, network, 53121, [(address, 53122)], 6)
        async with (asyncio.timeout(15), pipe.node(name + "-test", "container:" + rid,
                                                 "onebot_guard_check.cjs", "test", address) as client):
            if await relay.stdout.readline() != b"CONNECTED\n" or await relay.stdout.readline() != b"LOOPBACK\n":
                raise ConnectionError("出站检查或回环连接未通过。")
            relay.stdin.write(b"OK\n")
            await relay.stdin.drain()
            output, _ = await client.communicate()
            if client.returncode or output != b"OK\n" or sink.returncode is not None:
                raise ConnectionError("内核出站允许、阻断、到期或回环中转测试失败。")
