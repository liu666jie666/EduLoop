# 拾阶 · 家庭设备私网接入

适用于已通过本仓库安装并运行 EduLoop RC1 的 Ubuntu 24.04 主机。要求 Caddy、Docker、可达的公网 IPv4 和 UDP 51820。无需家庭固定 IP。客户端只把 10.66.66.1/32 发给服务器，无需 IP 转发或 NAT。若客户端所在网络已使用此地址，先解决冲突。不要与另一条接管相同路由的 VPN 同时启用。

## 1　准备服务器

先更换曾经公开的密码，保存未同步的作答。保留 SSH 与原有 HTTPS 入口。安全组允许入站 UDP 51820，动态来源可用 0.0.0.0/0。若主机已启用 UFW，还需在服务器执行 `sudo ufw allow 51820/udp`。不要为此新开公网 TCP 8081、8443、8791。不要直接启动此前未启用的 UFW。

从可信管理员终端运行下面的命令。将最后一个参数替换为服务器的公网 IPv4。脚本安装 WireGuard 工具及二维码生成器，在 /etc/wireguard 新建 wg-edu，创建独立的 eduloop-net 服务。它读取现有容器的 PUBLIC_ORIGIN，校验私网 POST 请求的来源后转给原服务。原域名、Caddy 主配置、应用容器、数据库和密钥均保留。日后变更 PUBLIC_ORIGIN 时需要同步更新 /etc/eduloop-net.caddyfile 中的 header_up Origin 并重启 eduloop-net。

```bash
sudo bash -c '
set -eu
cd /opt/eduloop-rc1
git fetch origin main
git show 6b58059b082af6753c52ad20c64fac3ede7b7b22:ops/private.py > /root/edu-private.py
echo "de93778c6da3601477e3c2309808215ba70b3f8b7d7412efc30a5885631d52db  /root/edu-private.py" | sha256sum -c -
python3 /root/edu-private.py install "$1"
' -- SERVER_PUBLIC_IPV4
```

看到 EDU_PRIVATE_OK 和 SHA-256 证书指纹后继续。若安装中断，查看 `sudo journalctl -u wg-quick@wg-edu -u eduloop-net -n 40`。不要贴私钥、二维码、配置全文或账户凭据。使用 `sudo edu-net status` 重新检查，已安装时无需反复运行安装器。

## 2　分别注册设备

在 [WireGuard 官方下载页](https://www.wireguard.com/install/) 安装对应应用。每次只生成一个二维码，立刻用对应设备添加隧道并启用。二维码包含设备私钥，避免使用录屏、会话记录或共享终端，不要拍照或转发。终端应足够宽，无法扫码时改用文件导入。

```bash
sudo edu-net add android
sudo edu-net add iphone
```

如需导出文件，可使用独立名称执行 `sudo edu-net add laptop /root/laptop.conf`，通过可信渠道导入后移除导出文件。客户端私钥不会保存在服务端登记表中。遗失时先 `sudo edu-net revoke android` 再重新添加。每台设备一套密钥，禁止共用。

## 3　信任私网证书

连接隧道，浏览器输入 http://10.66.66.1:8081/root.crt 下载公开根证书。该地址只负责证书下载，传输由 WireGuard 隧道保护。不要在此地址输入密码。与服务器 `sudo edu-net status` 给出的 SHA-256 指纹核对后信任。设备无法显示指纹时，可在可信电脑下载，执行 `openssl x509 -in root.crt -noout -fingerprint -sha256` 后安全传到设备。根证书会扩大设备对该 CA 签发证书的信任范围，只给自有设备安装。不得导出 root.key。

- Android 平板使用系统设置搜索“安装证书”，选择 CA 证书并导入 root.crt。部分厂商要求先设置锁屏密码，受管理设备可能禁止安装。建议使用最新版 Chrome。
- iPhone 使用 Safari 下载并允许安装描述文件，在设置 → 通用 → VPN 与设备管理中安装，再到通用 → 关于本机 → 证书信任设置，为核对过的根证书开启完全信任。建议使用 Safari。
- 如果出现证书警告，检查设备时间、根证书指纹和访问地址，停止登录直至系统信任正常。

## 4　两台设备分别验收

1. 打开 https://10.66.66.1:8443/readyz，确认无证书警告并得到 {"ready":true}。再打开 https://10.66.66.1:8443 。私网与域名是不同站点，需要重新登录，本机未同步草稿无法跨站点转移。
2. iPhone 登录家长端，复核并允许学生开题。Android 登录学生端，用模拟练习检查横竖屏、软键盘、草稿同步、刷新和交卷，确认记录只增加一条。
3. 有语音适配且已授权时，分别测试麦克风授权、录音、试听和转写。用虚构英文句子，不上传孩子的真实资料。未授权时用键盘作答。
4. 手机从 Wi-Fi 切到蜂窝网络，刷新并确认重新握手。学校网络可能限制 UDP。服务重启后短时间无法访问时，在客户端关闭并重新开启隧道。断开隧道后私网地址应不可达。
5. 通过以上检查后，若确认服务器只托管这一站点，可移除云防火墙中公网 TCP 80、443 的许可并停用 study 的 DNS 解析，保留 SSH 和 UDP 51820。共用服务器请仅停用相应站点，勿影响其他域名。关闭公网入口会影响原站点证书续期。此工具不会自动关闭公网，也不作备案豁免判断。

## 5　维护与回退

- 查看连接、指纹和健康状态用 `sudo edu-net status`，撤销单个设备用 `sudo edu-net revoke iphone`。
- 停用私网并取消开机自启用 `sudo edu-net stop`，恢复用 `sudo edu-net start`。停用保留配置，按需撤销云安全组及 UFW 中新增的 UDP 规则。若已停用原域名，回退前先恢复原入口并验证。
- 移除设备后还要在设备设置中删除根证书。服务器重装或根密钥泄漏后，应移除旧信任并重新配对。若云公网 IP 改变，更新客户端 Endpoint 及 /etc/eduloop-net/config.json 的 endpoint，切勿公开这个文件。
