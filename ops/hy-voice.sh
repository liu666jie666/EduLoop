#!/usr/bin/env bash
# Run from the RC1 checkout with the verified target revision as argument.
set -Eeuo pipefail
umask 077
cd /opt/eduloop-rc1
rev=${1:?missing target}
[[ $rev =~ ^[0-9a-f]{40}$ && $EUID == 0 ]]
exec 9>/run/eduloop-bootstrap.lock
flock -n 9
old=$(git rev-parse HEAD)
if [[ $old == "$rev" ]]; then echo '此版本已安装'; exit; fi
[[ $old == a33bb199b100d527007c24eb28a66c5d9fb8c473 ]] || { echo '请核对原安装版本'; exit 1; }
git diff --quiet HEAD -- || { echo '存在本地代码更改，停止更新'; exit 1; }
[[ -f EduLoop/.env && ! -L EduLoop/.env ]]
dc(){ (cd EduLoop && docker compose -p eduloop "$@"); }
cid=$(dc ps -q edu)
[[ $(docker inspect -f '{{.State.Health.Status}}' "$cid") == healthy ]]
[[ $(docker inspect -f '{{range .Mounts}}{{if eq .Destination "/data"}}{{.Name}}{{end}}{{end}}' "$cid") == eduloop_study-data ]]
image=eduloop-family:1.0.0-rc1
bak=$(mktemp -d /root/eduloop-voice.XXXXXXXX)
echo "原配置备份 $bak"
cp EduLoop/.env "$bak/env"
base=eduloop-family:before-voice-${bak##*.}
docker tag "$(docker inspect -f '{{.Image}}' "$cid")" "$base"
echo "$base" > "$bak/image"
restart=0
rollback(){
 trap - ERR INT TERM
 echo '更新失败，正在恢复原配置和镜像'
 cp "$bak/env" EduLoop/.env
 git checkout --detach "$old"
 docker tag "$base" "$image"
 if ((restart)); then dc up -d --no-build --force-recreate --wait --wait-timeout 100 edu; fi
 exit 1
}
trap rollback ERR INT TERM
git checkout --detach "$rev"
sha256sum --quiet -c KIT-SHA256SUMS
python3 ops/set-voice.py EduLoop/.env
dc config --quiet
# Layer only verified app files over the installed image. Never include .env.
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
install -m644 EduLoop/{service,models}.py EduLoop/static/tools.js "$stage/"
docker build --network none -t "$image" -f - "$stage" <<EOF
FROM $base
COPY service.py models.py /opt/edu/
COPY tools.js /opt/edu/static/
EOF
restart=1
dc up -d --no-build --force-recreate --wait --wait-timeout 100 edu
dc exec -T edu python -c 'import models,os; assert models.hy_voice() and os.environ["VOICE_KEY"]==os.environ["ENGLISH_KEY"] and os.environ["VOICE_KEY"] and os.environ["VOICE_URL"]==models.HY_ASR_URL'
curl -fsS http://127.0.0.1:8791/readyz
trap - ERR INT TERM
echo ' 已安装 Hy ASR，需在家长端单独授权并实测。'
