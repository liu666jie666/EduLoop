#!/bin/bash
set -eu
[[ ${GITHUB_ACTIONS:-} = true || ${RUNNER_ENVIRONMENT:-} = github-hosted || -f /etc/runner-images-release ]]
docker run -d --name eduloop-edu-1 -e PUBLIC_ORIGIN=https://previous.invalid -p 127.0.0.1:8791:8080 python:3.12-slim python -c '
import http.server
class Handler(http.server.BaseHTTPRequestHandler):
 def do_GET(self):
  self.send_response(200);self.end_headers();self.wfile.write(b"{\"ready\":true}")
 def do_POST(self):
  self.send_response(200 if self.headers["Origin"]=="https://previous.invalid" else 403);self.end_headers()
http.server.HTTPServer(("0.0.0.0",8080),Handler).serve_forever()'
sleep 2
trap 'journalctl --no-pager -u eduloop-net -n 12; systemctl is-active wg-quick@wg-edu || true' ERR
python3 ops/private.py install 1.1.1.1
edu-net add test /root/test.conf
edu-net add spare /root/spare.conf
sed -i 's/1.1.1.1:51820/127.0.0.1:51820/' /root/test.conf
ip netns add phone
ip link add wgtest type wireguard
ip link set wgtest netns phone
net(){ ip netns exec phone "$@"; }
wg-quick strip /root/test.conf > /root/stripped
net wg setconf wgtest /root/stripped
net ip address add 10.66.66.2/32 dev wgtest
net ip link set wgtest up
net ip route add 10.66.66.1/32 dev wgtest
net curl --max-time 8 -fsS http://10.66.66.1:8081/root.crt > /root/trusted.crt
cmp /root/trusted.crt /var/lib/eduloop-net/caddy/pki/authorities/local/root.crt
base=https://10.66.66.1:8443
check(){ net curl --max-time 6 --cacert /root/trusted.crt -fsS "$base/readyz"; }
check
net curl --cacert /root/trusted.crt -fsS -X POST -H "Origin: $base" "$base/api/state"
test "$(net curl --cacert /root/trusted.crt -s -o /dev/null -w '%{http_code}' -X POST -H 'Origin: https://wrong.invalid' "$base/api/state")" = 403
test "$(net curl -s -o /dev/null -w '%{http_code}' http://10.66.66.1:8081/root.key)" = 404
edu-net status
edu-net revoke spare
edu-net stop
edu-net start
# Toggle the mobile tunnel to initiate a fresh handshake after the server restarted.
net ip link set wgtest down
net ip link set wgtest up
net ip route replace 10.66.66.1/32 dev wgtest
check
edu-net revoke test
if check; then exit 1; fi
echo 'Tunnel, CA, origin, reboot of services, revocation passed'
