#!/usr/bin/env python3
"""Ubuntu 24.04, IPv4 only. A dedicated WireGuard service for the local EduLoop backend."""
import fcntl, ipaddress, json, os, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path
os.umask(0o077)
os.environ['PATH']='/usr/sbin:/usr/bin:/sbin:/bin'
D=Path('/etc/eduloop-net')
W=Path('/etc/wireguard/wg-edu.conf')
UNIT=Path('/etc/systemd/system/eduloop-net.service')
APP=Path('/usr/local/sbin/edu-net')
STATE=Path('/var/lib/eduloop-net')
CA=STATE/'caddy/pki/authorities/local/root.crt'
VPN='wg-quick@wg-edu'
WEB='eduloop-net'
IP='10.66.66.1'
SITE='https://'+IP+':8443'
def require(ok,msg):
    if not ok:raise SystemExit(msg)
def run(*cmd,data=None):
    return subprocess.run(cmd,check=True,input=data,stdout=subprocess.PIPE,text=True).stdout.strip()
def write(path,s,mode=0o600):
    with tempfile.NamedTemporaryFile(dir=path.parent,mode='w',delete=False) as f:
        f.write(s);f.flush();os.fchmod(f.fileno(),mode);os.fsync(f.fileno())
    os.replace(f.name,path)
def public(key):return run('wg','pubkey',data=key+'\n')
def server_text(config):
    rules=['INPUT ! -i lo -d '+IP+' -j DROP','INPUT -i %i -j DROP','INPUT -i %i -d '+IP+' -p tcp -m multiport --dports 8443,8081 -j ACCEPT','FORWARD -i %i -j DROP']
    lines=['[Interface]','Address = '+IP+'/24','ListenPort = 51820','PrivateKey = '+config['key']]
    rules[0]='INPUT ! -i %i -d '+IP+' ! -s '+IP+' -j DROP'
    for r in rules:lines.append('PreUp = iptables -w -I '+r)
    for r in reversed(rules):lines.append('PostDown = iptables -w -D '+r+' || true')
    for p in config['peers'].values():
        lines+=['','[Peer]','PublicKey = '+p['pub'],'AllowedIPs = '+p['ip']+'/32']
    return '\n'.join(lines)+'\n'
def save(c):
    write(W,server_text(c))
    write(D/'config.json',json.dumps(c))
def sync():
    if not Path('/sys/class/net/wg-edu').exists():return
    with tempfile.NamedTemporaryFile(dir=D,mode='w') as tmp:
        tmp.write(run('wg-quick','strip','wg-edu')+'\n');tmp.flush()
        run('wg','syncconf','wg-edu',tmp.name)
def check():
    for _ in range(30):
        if CA.exists() and subprocess.run(['curl','-fs','--max-time','2','--noproxy','*','--cacert',str(CA),SITE+'/readyz'],stdout=subprocess.PIPE).stdout.strip()==b'{"ready":true}':break
        time.sleep(1)
    else:raise SystemExit('未就绪，请检查 journalctl -u eduloop-net 和原容器状态')
    public_dir=STATE/'public'
    public_dir.mkdir(exist_ok=True)
    shutil.chown(public_dir,user=STATE.stat().st_uid,group=STATE.stat().st_gid)
    write(public_dir/'root.crt',CA.read_text(),0o644)
    print('EDU_PRIVATE_OK',SITE)
    print(run('openssl','x509','-in',CA,'-noout','-fingerprint','-sha256'))
    print('证书下载（仅限已连接设备） http://'+IP+':8081/root.crt')
def install(endpoint):
    ip=ipaddress.IPv4Address(endpoint)
    require(ip.is_global and not ip.is_multicast,'请输入本机公网 IPv4')
    require('VERSION_ID="24.04"' in Path('/etc/os-release').read_text(),'需要 Ubuntu 24.04')
    require(shutil.which('caddy') and Path('/usr/bin/caddy').exists(),'请先安装 Caddy')
    require(not any(p.exists() for p in (D,W,UNIT,APP,STATE,Path('/etc/eduloop-net.caddyfile'),Path('/sys/class/net/wg-edu'))),'发现原有安装，禁止覆盖。请用 edu-net status')
    for row in json.loads(run('ip','-j','-4','route')):
        dst=row.get('dst','default')
        if dst!='default':require(not ipaddress.ip_network(dst,strict=False).overlaps(ipaddress.ip_network('10.66.66.0/24')),'10.66.66.0/24 与已有网络冲突')
    require(not re.search(r':51820\s',run('ss','-lun')),'UDP 51820 已占用')
    require(json.loads(run('curl','--noproxy','*','-fsS','http://127.0.0.1:8791/readyz'))=={'ready':True},'EduLoop 未就绪')
    origin=run('docker','exec','eduloop-edu-1','printenv','PUBLIC_ORIGIN').rstrip('/')
    require(re.fullmatch(r'https://[A-Za-z0-9.-]+(:[0-9]+)?',origin),'请检查 PUBLIC_ORIGIN')
    if not all(shutil.which(t) for t in ('wg','wg-quick','qrencode','iptables')):
        subprocess.run(['apt-get','update'],check=True,umask=0o022)
        subprocess.run(['apt-get','install','-y','--no-remove','--no-install-recommends','wireguard-tools','qrencode','iptables'],check=True,umask=0o022)
    D.mkdir(mode=0o700)
    W.parent.mkdir(mode=0o700,exist_ok=True)
    write(APP,Path(__file__).read_text(),0o700)
    save(dict(endpoint=endpoint,key=run('wg','genkey'),peers={}))
    caddy="""{
    admin off
    auto_https disable_redirects
    skip_install_trust
}
https://10.66.66.1:8443 {
    bind 10.66.66.1
    tls internal
    @wrong {
        method POST
        not header Origin https://10.66.66.1:8443
    }
    respond @wrong 403
    reverse_proxy 127.0.0.1:8791 {
        header_up Origin ORIGIN_VALUE
    }
}
http://10.66.66.1:8081 {
    bind 10.66.66.1
    handle /root.crt {
        header Content-Type application/x-x509-ca-cert
        root * /var/lib/eduloop-net/public
        file_server
    }
    respond 404
}
""".replace('ORIGIN_VALUE',origin)
    write(Path('/etc/eduloop-net.caddyfile'),caddy,0o644)
    write(UNIT,"""[Unit]
Description=EduLoop private HTTPS
After=wg-quick@wg-edu.service
Requires=wg-quick@wg-edu.service
PartOf=wg-quick@wg-edu.service
[Service]
DynamicUser=yes
StateDirectory=eduloop-net
StateDirectoryMode=0700
Environment=XDG_DATA_HOME=/var/lib/eduloop-net
Environment=XDG_CONFIG_HOME=/var/lib/eduloop-net
ExecStart=/usr/bin/caddy run --config /etc/eduloop-net.caddyfile --adapter caddyfile
Restart=on-failure
RestartSec=5
NoNewPrivileges=yes
ProtectHome=yes
ProtectSystem=strict
PrivateTmp=yes
UMask=0077
[Install]
WantedBy=multi-user.target
""",0o644)
    run('systemctl','daemon-reload')
    run('systemctl','enable','--now',VPN,WEB)
    check()
def manage(cmd,args):
    c=json.loads((D/'config.json').read_text())
    peers=c['peers']
    if cmd=='stop':
        run('systemctl','disable','--now',WEB,VPN);print('私网入口已停止，保留配置');return
    if cmd=='start':
        run('systemctl','enable','--now',VPN,WEB);check();return
    if cmd=='status':
        print('已登记设备',[(k,p['ip']) for k,p in peers.items()])
        if Path('/sys/class/net/wg-edu').exists():
            stamps=dict(line.split() for line in run('wg','show','wg-edu','latest-handshakes').splitlines())
            for name,p in peers.items():
                t=int(stamps.get(p['pub'],0));print(name,'上次握手距今 %d 秒'%(time.time()-t) if t else '未握手')
        check();return
    require(cmd in ('add','revoke') and 1<=len(args)<=2 and re.fullmatch('[a-zA-Z0-9_-]{1,24}',args[0]),'设备名使用英文、数字、下划线或短横线')
    name=args[0]
    if cmd=='revoke':
        require(name in peers,'设备不存在')
        del peers[name];save(c);sync();print('已撤销',name);return
    require(name not in peers,'设备名已存在。原私钥不保留，遗失请先撤销')
    out=Path(args[1]) if len(args)==2 else None
    if out:require(out.is_absolute() and not out.exists() and out.parent.is_dir(),'请指定未使用的绝对路径')
    else:require(sys.stdout.isatty(),'二维码只能显示在交互终端')
    addr=next((str(x) for x in ipaddress.ip_network('10.66.66.0/24').hosts() if str(x)!=IP and all(str(x)!=p['ip'] for p in peers.values())),None)
    require(addr,'地址已用尽')
    key=run('wg','genkey')
    client=f"""[Interface]
PrivateKey = {key}
Address = {addr}/32
MTU = 1380

[Peer]
PublicKey = {public(c['key'])}
Endpoint = {c['endpoint']}:51820
AllowedIPs = {IP}/32
PersistentKeepalive = 25
"""
    if out:
        with out.open('x') as f:f.write(client)
    else:
        print('仅供本设备扫码，勿截图分享。')
        subprocess.run(['qrencode','-t','ANSIUTF8','-m','2'],input=client,text=True,check=True)
    peers[name]={'pub':public(key),'ip':addr}
    save(c);sync();print('已登记',name,addr)
if __name__=='__main__':
    require(os.geteuid()==0,'请使用 sudo')
    lock=open('/run/eduloop-net.lock','a')
    fcntl.flock(lock,fcntl.LOCK_EX)
    require(len(sys.argv)>=2,'edu-net install 公网IPv4 | add 名称 [导出路径] | revoke 名称 | status | stop | start')
    if sys.argv[1]=='install' and len(sys.argv)==3:install(sys.argv[2])
    else:manage(sys.argv[1],sys.argv[2:])
