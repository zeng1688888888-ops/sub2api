#!/bin/sh
# Operates the dedicated project only. No website compose file, down, pull or login command.
set -eu
cd "$(dirname "$0")"
settings=/srv/velora-qq/client.env

base() {
    docker compose --env-file "$settings" -p velora-qq -f compose.yml "$@"
}
full() {
    docker compose --env-file "$settings" -p velora-qq -f compose.yml -f compose.client.yml "$@"
}

case "${1:-status}" in
    check)  shift; exec python3 -E -s -B check_deploy.py "$@" ;;
    build)  base build astrbot ;;
    stage)  base up -d --no-build --wait --wait-timeout 120 bridge astrbot ;;
    unstage) base stop astrbot bridge ;;
    start)  full up -d --no-build --wait --wait-timeout 120 ;;
    status) base exec -T astrbot python -B docker_worker.py --status ;;
    relink) base up -d --no-deps --force-recreate --wait --wait-timeout 30 bridge ;;
    pause)  base stop bridge ;;
    stop)   full stop onebot astrbot bridge ;;
    *) echo 'usage: sh qqctl.sh check [site-container] | build|stage|unstage|start|status|relink|pause|stop' >&2; exit 2 ;;
esac
