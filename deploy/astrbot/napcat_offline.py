"""Local compatibility test only: no account, network, shell launcher, user mounts or login state."""

import argparse
import hashlib
import io
import json
import re
import secrets
import subprocess
import tarfile
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

from astrbot_plugin_velora.probe import NAPCAT_CONTROLS
from docker_onebot import DockerPipe, IMAGE_ID
from windows_local import service_env

# Content pins from initialencounter/napcat.nix, revision 6495193a34cc494ebbe5d168aec111967376486c.
# They are historical cross-checks, not vendor signatures or authorization to go online.
SHELL = '1345603985a24e7a48f7125916f0fb7116af2da0d2c3e21e380235b8fd580250'
QQ = '4d510759df25c9f85c7e3e84f375c3685ab62fbe70b4d348f7ba2c1ba882bee0'
SCRIPTS = {'napcat.mjs', 'conout-D9oph_Le.js', 'worker/conoutSocketWorker.mjs'}
QQ_FILES = {'qq', 'liblinux_compat.so', 'libffmpeg.so', 'icudtl.dat', 'snapshot_blob.bin', 'v8_context_snapshot.bin',
            'LICENSE.electron.txt', 'LICENSES.chromium.html', 'resources/app/wrapper.node', 'resources/app/package.json',
            'resources/app/libbugly.so', 'resources/app/libcrbase.so', 'resources/app/sharp-lib/libvips-cpp.so.42',
            'resources/app/cacert.pem', 'resources/app/pub.key'}


def verify(stream, expected):
    if hashlib.file_digest(stream, 'sha256').hexdigest() != expected:
        raise SystemExit('安装包与独立历史清单不符，未构建或启动。')
    stream.seek(0)


def add(archive, name, data):
    if not name or any(part in ('', '.', '..') for part in name.split('/')) or '\\' in name:
        raise ValueError('Invalid build path')
    item = tarfile.TarInfo(name)
    item.size, item.mode = len(data), 0o555 if name == 'runtime/qq/qq' else 0o444
    archive.addfile(item, io.BytesIO(data))


def include_shell(name):
    path = PurePosixPath(name)
    return name in SCRIPTS or (name.startswith('node_modules/') and not name.endswith('/')
                               and path.suffix in ('.js', '.mjs', '.json'))


def add_qq(archive, stream):
    # Read only regular files from the data member. Never unpack to the host or execute DEB maintainer scripts.
    if stream.read(8) != b'!<arch>\n':
        raise ValueError('Invalid DEB')
    while header := stream.read(60):
        if header[:16].strip() == b'data.tar.xz/':
            break
        size = int(header[48:58])
        stream.seek(size + size % 2, 1)
    else:
        raise ValueError('Missing DEB data')
    remaining = {'./opt/QQ/' + name: name for name in QQ_FILES}
    with tarfile.open(fileobj=stream, mode='r|xz') as package:
        for entry in package:
            if entry.name in remaining and entry.isfile():
                add(archive, 'runtime/qq/' + remaining.pop(entry.name), package.extractfile(entry).read())
    if remaining:
        raise ValueError('Incomplete QQ runtime')


def build_context(output, shell, qq, base):
    verify(shell, SHELL)
    verify(qq, QQ)
    if not IMAGE_ID.fullmatch(base):
        raise ValueError('Invalid image ID')
    # COPY only. The resulting diagnostic image cannot start the client by default.
    dockerfile = f'''FROM {base}
COPY runtime/ /opt/check/
ENV HOME=/tmp NAPCAT_WORKDIR=/opt/check/state NAPCAT_DISABLE_PIPE=1 NAPCAT_DISABLE_MULTI_PROCESS=1 \\
    NAPCAT_DISABLE_BYPASS=1 NAPCAT_DISABLE_TIME_SYNC=1 NAPCAT_DISABLE_FFMPEG_DOWNLOAD=1
USER 1000:1000
WORKDIR /opt/check/napcat
ENTRYPOINT ["/usr/bin/false"]
'''
    with tarfile.open(fileobj=output, mode='w') as archive:
        add(archive, 'Dockerfile', dockerfile.encode('ascii'))
        for name, value in NAPCAT_CONTROLS.items():
            add(archive, 'runtime/state/config/' + name, json.dumps(value).encode('ascii'))
        add(archive, 'runtime/napcat/package.json', b'{"type":"module"}')
        with zipfile.ZipFile(shell) as bundle:
            if not SCRIPTS.issubset(bundle.namelist()):
                raise ValueError('Incomplete NapCat runtime')
            for name in sorted(bundle.namelist()):
                if include_shell(name):
                    add(archive, 'runtime/napcat/' + name, bundle.read(name))
        add_qq(archive, qq)
    output.seek(0)


def check_base(pipe, base):
    if not IMAGE_ID.fullmatch(base) or base == pipe.node_image:
        raise SystemExit('缺少独立依赖镜像 ID。')
    fmt = '[{{json .Id}},{{json .RootFS.Layers}},{{json (index .Config "Volumes")}},{{json (index .Config "OnBuild")}}]'
    raw = pipe.read('image', 'inspect', '--format', fmt, pipe.node_image, base)
    try:
        (node, layers, _, _), (image, deps, volumes, triggers) = [json.loads(row) for row in raw.splitlines()]
        if (node != pipe.node_image or image != base or not layers or not isinstance(deps, list)
                or deps[:-1] != layers or volumes or triggers):
            raise ValueError
    except (ValueError, TypeError):
        raise SystemExit('基础镜像或本地依赖层不符。') from None


def runtime_args(image, *, check_version=False):
    if not IMAGE_ID.fullmatch(image):
        raise ValueError('Invalid local image')
    # Stock Node lacks QQ's native runtime. Require the original executable to explicitly support
    # Electron's Node mode. Never patch the executable, disable Chromium sandboxing, or inject a library.
    command = ['-p', '"runtime:" + process.versions.node'] if check_version else ['/opt/check/napcat/napcat.mjs']
    return ['run', '--rm', '--pull=never', '--network=none', '--user=1000:1000', '--read-only',
            '--cap-drop=ALL', '--security-opt=no-new-privileges:true', '--log-driver=none',
            '--name=velora-qq-offline-' + secrets.token_hex(8), '--pids-limit=96', '--memory=768m', '--cpus=1',
            '--ulimit=core=0', '--tmpfs=/tmp:rw,nosuid,nodev,noexec,size=96m,mode=1777',
            *['--tmpfs=/opt/check/state/' + folder + ':rw,nosuid,nodev,noexec,size=16m,mode=700,uid=1000,gid=1000'
              for folder in ('logs', 'cache')], '--env=ELECTRON_RUN_AS_NODE=1', '--entrypoint=/usr/bin/timeout', image,
            '--kill-after=2s', '6s' if check_version else '18s', '/opt/check/qq/qq', *command]


def require_runtime(status, data):
    version = re.fullmatch(rb'runtime:(\d+\.\d+\.\d+)\s*', data)
    if not status and version:
        return version[1].decode('ascii')
    error = data.lower()
    if (b'zygote_host_impl_linux.cc' in error and b'sandbox' in error
            and (b'user namespace' in error or b'no usable sandbox' in error)):
        raise SystemExit(f'QQ 运行时初始化沙箱失败（用户命名空间，退出码 {status}）。未进入 NapCat 或登录，'
                         '保留沙箱、默认容器权限和网络隔离。')
    raise SystemExit(f'无法确认 QQ 自带运行时支持 Node 模式（退出码 {status}），停止。未启动 NapCat。')


def diagnose(status, data):
    # Do not display or save third-party output, including any QR, credentials or chat payload.
    markers = {'shell': 'NapCat Shell App Loading...', 'core': 'NapCat.Core Version:',
               'webui_off': 'WebUI is disabled by configuration.', 'bypass_off': 'Bypass已通过环境变量禁用',
               'unexpected_plugin': 'napcat-plugin-builtin', 'native_error': 'ERR_DLOPEN_FAILED',
               'read_only': 'EROFS', 'permission': 'EACCES', 'missing_file': 'ENOENT',
               'binary_incompatible': 'undefined symbol', 'wrong_node_version': 'NODE_MODULE_VERSION',
               'version_conflict': 'GLIBC_', 'missing_dependency': 'Cannot find module',
               'unexpected_packet': '[PacketHandler] 加载成功', 'unexpected_db': '已启用数据库辅助支持能力',
               'missing_module': 'ERR_MODULE_NOT_FOUND', 'startup_error': '启动失败'}
    found = {key for key, text in markers.items() if text.encode() in data}
    print('容器退出码：', status, '，检测到：', ', '.join(sorted(found)) or '无已知标记')
    for dep in set(re.findall(rb'\b(lib[A-Za-z0-9_.+-]{1,50}\.so(?:\.\d+)*): cannot open shared object', data)):
        print('缺少运行库：', dep.decode('ascii'))
    if status != 124 or found != {'shell', 'core', 'webui_off', 'bypass_off'}:
        raise SystemExit('未能确认限制下的核心初始化，未开放网络。')
    print('断网启动检查通过：仅确认核心及禁用配置的启动标记，不代表登录或消息可用。')


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for arg in ('shell', 'qq', 'deps-id'):
        parser.add_argument('--' + arg, type=Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='velora-offline-') as tmp:
        pipe = DockerPipe(tmp, service_env(), offline=True)
        pipe.preflight()
        base = args.deps_id.read_text(encoding='ascii').strip()
        check_base(pipe, base)
        image_file = Path(tmp) / 'offline.id'
        options = dict(env=pipe.env, cwd=pipe.directory)
        with tempfile.TemporaryFile(dir=tmp) as context, args.shell.open('rb') as shell, args.qq.open('rb') as qq:
            build_context(context, shell, qq, base)
            print('整包指纹一致。仅向本地引擎传递筛选后的文件，不含宿主账号或登录资料。', flush=True)
            subprocess.run([*pipe.cli, 'build', '--quiet', '--network=none', '--pull=false', '--iidfile', image_file, '-'],
                           stdin=context, check=True, timeout=180, **options)
        image = image_file.read_text(encoding='ascii').strip()
        version = subprocess.run([*pipe.cli, *runtime_args(image, check_version=True)], stdin=subprocess.DEVNULL,
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=24, **options)
        print('QQ 自带运行环境：', require_runtime(version.returncode, version.stdout), flush=True)
        run = subprocess.run([*pipe.cli, *runtime_args(image)], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, timeout=40, **options)
        diagnose(run.returncode, run.stdout)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError, tarfile.TarError, zipfile.BadZipFile) as exc:
        raise SystemExit(f'断网检查未完成（{type(exc).__name__}），请核对本机构建材料和 Docker 引擎。') from None
