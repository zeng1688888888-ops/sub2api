"""Read-only check before deploying QQ. Standard library; no installation or .env required."""

import re
import subprocess
import sys
from pathlib import PureWindowsPath


# Ask the engine for these fields only, never all of inspect, .Config.Env or logs.
SITE = '''{{.State.Status}}
{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}
{{.HostConfig.NetworkMode}}
{{.Config.Image}}
{{with .Config.Labels}}{{index . "com.docker.compose.project"}}{{end}}
{{with .Config.Labels}}{{index . "com.docker.compose.service"}}{{end}}
{{with .Config.Labels}}{{index . "com.docker.compose.project.config_files"}}{{end}}
{{range .Mounts}}{{if eq .Destination "/app/sub2api"}}mounted{{end}}{{end}}
{{range index .NetworkSettings.Ports "8080/tcp"}}{{.HostIp}};{{end}}
END'''


def check(container='sub2api', docker=('docker',)):
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]*', container):
        raise SystemExit('请只填写原网站容器名。')

    def read(*args):
        try:
            return subprocess.run([*docker, *args], capture_output=True, text=True, encoding='utf-8',
                                  check=True, timeout=15).stdout.strip()
        except (OSError, UnicodeError, subprocess.SubprocessError):
            raise SystemExit('不能读取 Docker 信息。请核对本机引擎、Compose 插件、权限及网站容器名。') from None

    version = read('compose', 'version', '--short')
    match = re.fullmatch(r'v?(\d+)\.(\d+)(?:\.\d+)?(?:[-+][\w.-]+)?', version)
    if not match or tuple(map(int, match.groups())) < (2, 24):
        raise SystemExit('网站可选覆盖文件需要 Docker Compose 2.24.0 或更新版本。')
    engine = read('info', '--format', '{{.OSType}}/{{.Architecture}} {{.NCPU}} {{.MemTotal}}')
    platform, cpus, memory = engine.split()
    if not platform.startswith('linux/'):
        raise SystemExit('同机方案要求 Linux 容器。')
    print(f'引擎：{platform}，Compose {version}，共 {cpus} CPU / {int(memory) // (1024**2)} MiB（不是空闲量）')
    fields = read('container', 'inspect', '--format', SITE, container).splitlines()
    if len(fields) != 10 or fields[-1] != 'END':
        raise SystemExit('容器元数据格式异常，停止检查。')
    state, health, network, image, project, service, files, binary, ports, _ = fields
    tag = image.rsplit(':', 1)[-1]
    label = tag if re.fullmatch(r'v?\d+\.\d+\.\d+|latest', tag) else '自定义标签或摘要'
    print(f'网站：{state}，健康状态 {health}，镜像标签 {label}')
    if not project or service != 'sub2api' or not files or project == 'velora-qq':
        raise SystemExit('未确认独立的原网站 Compose 项目或服务名不是 sub2api，请先核对实际部署方式。')
    # Docker Desktop can record a Windows path even for a Linux container.
    names = [PureWindowsPath(path.strip()).name for path in files.split(',')]
    print('原 Compose 文件顺序（省略目录）：' + ' → '.join(
        name if re.fullmatch(r'[a-zA-Z0-9_.-]+\.ya?ml', name) else '自定义文件' for name in names))
    if len(names) > 1 or tag == '0.2.35':
        print('提醒：保留原覆盖文件，检查其中是否固定旧版镜像或有共用网站网络的服务。')
    if ports and any(ip not in ('127.0.0.1', '::1') for ip in ports.rstrip(';').split(';')):
        print('提醒：8080 映射不只限本机。上线前核对源站防火墙及反代，禁止公网直连。')
    if binary or network == 'host' or network.startswith('container:'):
        raise SystemExit('检测到外部挂载的网站程序或共享网络，不能套用默认升级流程。')
    if state != 'running' or health not in ('healthy', 'none'):
        raise SystemExit('请先确认原网站运行正常，不要接入机器人。')
    if health == 'none':
        print('提醒：容器未配置健康检查，请单独验证网站 /health。')
    print('仅完成只读结构检查。还需核对备份、实际可用资源、站内端口 8080、新网站镜像和 Linux QQ 客户端。')


if __name__ == '__main__':
    if len(sys.argv) > 2:
        raise SystemExit('用法：python3 check_deploy.py [网站容器名]')
    check(*sys.argv[1:])
