#!/usr/bin/env bash
# Read-only checks. Never sources .env, displays secrets, or starts containers.
set -eu
cd "$(dirname "$0")/EduLoop"
project=${1:-eduloop}
mode=${2:-new}
[[ "$project" =~ ^[a-z0-9][a-z0-9_-]*$ ]] || { echo '请核对项目名'; exit 2; }
[[ "$mode" == new || "$mode" == upgrade ]] || { echo '模式为 new 或 upgrade'; exit 2; }
for program in python3 curl docker; do
 command -v "$program" >/dev/null || { echo "缺少 $program"; exit 1; }
done
python3 - <<'PY'
import sys,shutil
if sys.version_info<(3,12):raise SystemExit('请准备 Python 3.12 或更高版本，建议使用 3.12')
print('Python',sys.version.split()[0], '工作目录剩余空间 %.1f GiB'%(shutil.disk_usage('.').free/2**30))
PY
python3 deploy.py verify
docker version --format 'Docker Engine {{.Server.Version}}'
docker compose version
docker compose up --help | grep -Eq -- '(^|[[:space:]])--wait([[:space:]]|$)' || { echo 'Compose 需要支持 up --wait'; exit 1; }
volumes=$(docker volume ls -q)
vol="${project}_study-data"
if [[ "$mode" == new ]]; then
 if grep -Fxq "$vol" <<< "$volumes"; then echo "已存在 $vol，请核对旧项目，禁止删卷重装"; exit 1; fi
 python3 - <<'PY'
import socket
with socket.socket() as s:
 try:s.bind(('127.0.0.1',8791))
 except OSError:raise SystemExit('127.0.0.1:8791 不可用，请先核对占用情况')
PY
else
 grep -Fxq "$vol" <<< "$volumes" || { echo "未找到 $vol，请检查原项目名"; exit 1; }
 id=$(docker ps --filter "label=com.docker.compose.project=$project" --filter "label=com.docker.compose.service=edu" --format '{{.ID}}')
 [[ -n "$id" && "$id" != *$'\n'* ]] || { echo '原项目必须有一个正在运行的 edu 容器'; exit 1; }
 actual=$(docker inspect -f '{{range .Mounts}}{{if eq .Destination "/data"}}{{.Name}}{{end}}{{end}}' "$id")
 [[ "$actual" == "$vol" ]] || { echo '原容器的 /data 与预期命名卷不符，停止升级'; exit 1; }
fi
if [[ -f .env ]]; then
 python3 - <<'PY'
from pathlib import Path
from deploy import origin
if Path('.env').stat().st_mode & 0o077:raise SystemExit('请运行 chmod 600 .env')
print('HTTPS 站点',origin())
PY
 docker compose -p "$project" config --quiet
else
 echo '尚未生成 .env。完成配置后请重跑本检查。'
fi
echo "基础预检完成。模式 $mode，项目 $project。尚需镜像测试和 HTTPS 验收。"
