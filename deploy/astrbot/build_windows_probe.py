"""Build a self-contained x64 Windows check from two pinned, pre-downloaded archives."""

import hashlib
import io
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
INPUT = HERE.parents[1] / "output/astrbot-local"
OUTPUT = INPUT / "windows-probe"

# python.org/downloads/release/python-31411/ and pypi.org/project/websockets/15.0.1/#files
PYTHON = ("python-3.14.11-embed-amd64.zip", "52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964")
WHEEL = ("websockets-15.0.1-py3-none-any.whl", "f7a866fbc1e97b5c617ee4116daaa09b722101d4a3c170c787450ba409f9736f")
RUNTIME = (
    "python.exe", "python314.dll", "python314.zip", "python314._pth", "LICENSE.txt",
    "vcruntime140.dll", "vcruntime140_1.dll", "libcrypto-3.dll", "libssl-3.dll",
    "_asyncio.pyd", "_hashlib.pyd", "_overlapped.pyd", "_queue.pyd", "_socket.pyd",
    "_ssl.pyd", "select.pyd", "unicodedata.pyd",
)


def verified(archive):
    name, expected = archive
    data = (INPUT / name).read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"Unexpected SHA-256 for {name}. Do not use this file.")
    return ZipFile(io.BytesIO(data))


def archive(files):
    # No timestamps, file-system metadata, absolute paths or directory traversal.
    out = io.BytesIO()
    with ZipFile(out, "w") as z:
        for name, data in sorted(files.items()):
            z.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)
    return out.getvalue()


def launcher(option=""):
    return ('@echo off\r\nsetlocal DisableDelayedExpansion\r\n'
            f'"%~dp0runtime\\python.exe" -I -S -B -X utf8 "%~dp0check.pyz"{option}\r\n'
            'set "rc=%errorlevel%"\r\npause\r\nexit /b %rc%\r\n').encode("ascii")


def build():
    app = {
        "__main__.py": (HERE / "windows_probe.py").read_bytes(),
        "local_guards.py": (HERE / "local_guards.py").read_bytes(),
        "astrbot_plugin_velora/__init__.py": b"",
        "astrbot_plugin_velora/onebot.py": (HERE / "astrbot_plugin_velora/onebot.py").read_bytes(),
        "astrbot_plugin_velora/probe.py": (HERE / "astrbot_plugin_velora/probe.py").read_bytes(),
    }
    with verified(WHEEL) as ws:
        for name in ws.namelist():
            if name.startswith("websockets/") and name.endswith(".py"):
                app[name] = ws.read(name)
        app["websockets/LICENSE"] = ws.read("websockets-15.0.1.dist-info/LICENSE")

    guide = (HERE / "windows_probe_guide.txt").read_text(encoding="utf-8")
    bundle = {
        "check.pyz": archive(app), "1-Offline.cmd": launcher(), "2-QQ-Test.cmd": launcher(" --probe"),
        "README.txt": guide.replace("\n", "\r\n").encode("utf-8-sig"),
        "websockets-LICENSE.txt": app["websockets/LICENSE"],
    }
    with verified(PYTHON) as runtime:
        for name in RUNTIME:
            bundle["runtime/" + name] = runtime.read(name)
    return archive(bundle)


if __name__ == "__main__":
    package = build()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    path = OUTPUT / "Velora-QQ-Test-Win64.zip"
    path.write_bytes(package)
    digest = hashlib.sha256(package).hexdigest()
    path.with_suffix(".zip.sha256").write_text(f"{digest}  {path.name}\n", encoding="ascii")
    print(f"{path}\nSHA256: {digest}")
