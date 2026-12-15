#!/usr/bin/env bash
# Fresh Ubuntu 24.04 host. Private backend only. No changes to SSH, firewall or reverse proxy.
set -Eeuo pipefail
umask 077
die(){ printf '%s\n' "$*" >&2; exit 1; }
[[ $EUID == 0 ]] || die '请使用 sudo bash 执行'
source /etc/os-release
[[ $ID == ubuntu && $VERSION_ID == 24.04 ]] || die '只适用于 Ubuntu 24.04'
[[ $# -eq 0 ]] || die '本脚本不接收参数或密码'
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
unset DOCKER_HOST DOCKER_CONTEXT COMPOSE_FILE COMPOSE_PROJECT_NAME COMPOSE_PROFILES COMPOSE_ENV_FILES
cd /
exec 9>/run/eduloop-bootstrap.lock
flock -n 9 || die '已有安装进程'
target=/opt/eduloop-rc1
rev=a33bb199b100d527007c24eb28a66c5d9fb8c473
[[ ! -L $target ]] || die '目标路径异常'
if [[ -e $target ]]; then
  [[ -f $target/.bootstrap && $(cat "$target/.bootstrap") == "$rev" ]] || die '目录已存在，禁止覆盖'
fi
packages=()
for cmd in git curl python3; do
  command -v "$cmd" >/dev/null || packages+=("$cmd")
done
if ! command -v docker >/dev/null; then
  [[ ! -e /var/lib/docker && ! -e /var/run/docker.sock ]] || die '发现既有 Docker 数据，请人工核对'
  packages+=(docker.io docker-compose-v2)
elif ! docker compose version >/dev/null 2>&1; then
  die '现有 Docker 缺少 Compose v2，请先补齐原来源的 Compose 插件'
fi
if (( ${#packages[@]} )); then
  apt-get update
  DEBIAN_FRONTEND=noninteractive apt-get install -y --no-remove --no-install-recommends ca-certificates "${packages[@]}"
fi
docker info >/dev/null || die '请检查 Docker 服务状态'
if [[ ! -e $target ]]; then
  temp=$(mktemp -d /opt/edu-stage.XXXXXXXX)
  trap 'rm -rf -- "$temp"' EXIT
  umask 022
  git clone --no-checkout https://github.com/liu666jie666/EduLoop.git "$temp/repo"
  git -C "$temp/repo" checkout --detach "$rev"
  umask 077
  chmod 700 "$temp/repo"
  echo "$rev" > "$temp/repo/.bootstrap"
  mv -T "$temp/repo" "$target"
fi
cd "$target"
[[ $(git rev-parse HEAD) == "$rev" ]] || die '发布版本不符'
git diff --exit-code --quiet HEAD -- || die '已跟踪文件发生变化，请人工核对'
sha256sum --quiet -c KIT-SHA256SUMS
cd EduLoop
dc=(docker compose -f compose.yaml -p eduloop)
if [[ ! -e ../.started ]]; then
  bash ../preflight.sh eduloop new
  if [[ ! -e .env ]]; then
    python3 deploy.py init --origin https://eduloop.invalid
  fi
  bash ../preflight.sh eduloop new
  python3 deploy.py test
  volumes=$(docker volume ls -q)
  if grep -Fxq eduloop_study-data <<< "$volumes"; then die '发现已有数据卷，停止'; fi
  "${dc[@]}" up -d --no-build --wait --wait-timeout 100 edu
  touch ../.started
fi
[[ $("${dc[@]}" port edu 8080) == 127.0.0.1:8791 ]] || die '请检查端口映射'
curl --noproxy '*' --max-time 10 -fsS http://127.0.0.1:8791/readyz | python3 -c 'import json,sys
if json.load(sys.stdin)!={"ready":True}:sys.exit("健康检查失败")'
"${dc[@]}" exec -T edu python manage.py status >/dev/null
echo 'EDULOOP_LOCAL_OK  后端本机健康检查通过。未配置 HTTPS 入口。'
