# 拾阶 EduLoop｜家庭服务器部署 SOP
## 01  开始前先选路径
> 适用版本为 1.0.0-rc.1。范围是一个家庭、一个家长和一个学生。部署阶段只使用合成数据。未完成教材、模型与真机验收前，暂缓正式使用学生资料。
### 首次安装与旧版升级，二选一
首次安装按第 1、2、3、4 页执行。已有 v0.8 的服务器按第 1、5、3、4 页执行。故障处理见第 6 页。更早版本先读 EduLoop/UPGRADE.md。升级切勿执行 init 或 install。
### 环境与文件
准备 Linux 主机、Bash、Python 3.12、Docker Engine、支持 up --wait 的 Compose v2、curl、unzip。账号需要能操作 Docker。首次构建需获取基础镜像、Debian 软件包和 Python 依赖。请在加密磁盘上使用独立数据卷。
示例采用同一主机上的 HTTPS 反向代理。先准备域名、有效证书和家庭网络或 VPN 访问限制。服务器和目标平板都应能解析该域名并信任证书。请将 study.example.com 换成你的实际域名。
### 解压到新目录
将整个部署包上传到服务器。以下命令在压缩包所在目录执行。如果目录已存在，请换空目录，切勿覆盖原安装。项目默认名为 eduloop。
```bash
mkdir eduloop-rc1
unzip EduLoop-RC1-DeployKit.zip -d eduloop-rc1
cd eduloop-rc1
sha256sum -c KIT-SHA256SUMS
cd EduLoop
python3 deploy.py verify
docker compose ls
```
校验应显示 OK 和“交付文件校验通过”。从这里开始，所有命令都在新目录的 EduLoop 内执行，除非另有说明。命令以 Markdown 版为准。
> preflight.sh 只检查环境和项目状态。它不会启动容器或读取并打印账号口令。校验失败、旧项目名不明或已有卷来源不明时，请停止操作。
## 02  首次安装
> 仅适用于没有旧学习档案的新项目。每个命令成功后再运行下一条。若中途断开终端，请回到 EduLoop 目录并重新设置 ORIGIN。
### 1　预检和生成配置
```bash
ORIGIN=https://study.example.com
bash ../preflight.sh eduloop new
python3 deploy.py init --origin "$ORIGIN"
chmod 600 .env
bash ../preflight.sh eduloop new
```
首次预检提示尚无 .env 属于正常情况。init 只运行一次。用本机编辑器查看 .env，分别保管 PARENT_PASSWORD 和 STUDENT_PASSWORD。不要上传口令、密钥或配置截图。PUBLIC_ORIGIN 须与浏览器站点一致，不含路径和末尾斜杠。
### 2　先配置同机反向代理
将下方示例合入现有 Caddy 配置，先替换域名。不要覆盖其他站点。也可使用原有网关，将整个站点根路径代理至同一地址，保留原 Host 和 Origin。限制请求体为 16 MB。未启动应用时，上游暂不可达。
```text
study.example.com {
    request_body {
        max_size 16MB
    }
    reverse_proxy 127.0.0.1:8791
}
```
使用系统服务管理的 Caddy 时，可按下方命令验证、重载。其他网关使用对应管理方式。应用仅绑定宿主机回环端口，不要开放 8791 或直接发布项目目录。
```bash
sudo caddy validate --config /etc/caddy/Caddyfile
sudo systemctl reload caddy
```
### 3　测试并安装
```bash
python3 deploy.py test
python3 deploy.py install
```
install 会再次构建并测试，随后创建命名卷、启动服务并检查 HTTPS。若最后一步报错，先看第 6 页，确认容器是否已经运行。
## 03  验收与交接
> 以下命令使用默认项目 eduloop。升级用户必须把所有项目名换成原项目名。首页可打开只说明静态页面可用，仍要检查数据库、登录、保存与重连。
### 1　检查容器和两条访问路径
```bash
ORIGIN=https://study.example.com
docker compose -p eduloop ps
curl -fsS http://127.0.0.1:8791/readyz
curl -fsS "$ORIGIN/readyz"
docker compose -p eduloop exec -T edu tesseract --list-langs
python3 deploy.py check --project eduloop
```
预期 edu 为 healthy，两个地址都返回 {"ready":true}，语言包包含 chi_sim 和 eng，最后的命令报告 HTTPS 站点与容器检查通过。失败时不要跳过证书验证。
### 2　用合成资料走一轮
01　家长访问 HTTPS 根地址并登录。在“管理”核对版本、时区、休息时间、磁盘和识别字库。未核对教材时保持试练，勿开启正式掌握证据。
02　在“复核”确认当前队列。用另一浏览器登录学生账号，确认不能进入管理、备份和模型授权。选择一道专项题，输入答案和步骤，看到已保存后刷新。
03　在同一页面断网修改草稿，恢复网络后核对同步结果。交卷一次，刷新并核对作答次数。错误或开放题由家长核分。横屏、竖屏和软键盘分别检查。
04　用无姓名的中文印刷样卷测试遮挡和识别，确认错题只入箱一次。用模拟卷验证分科和总分。周测缺样时应显示不可比。随后按第 4 页完成备份实测。
### 3　区分试点与正式使用
默认 REVIEW_POLICY=human，适合受控试点。正式审核需独立账号与兼容端点，填写 REVIEW_URL、REVIEW_MODEL、REVIEW_KEY、REVIEW_COST、REVIEW_RETENTION 并改为 agent。重建后在家长页核实接收方并授权。英语反馈和转写可选。
> 验收记录应包含项目名、域名、版本、设备和浏览器、负责人、备份日期、恢复结果及未通过项。教材、独立审核、平板与异机恢复均通过后再考虑使用真实资料。
## 04  备份、校验与恢复
> 数据卷包含数据库和 /data/key。卷内日快照只能应对部分故障。请将备份与对应密钥分别保管在不同介质上。丢失原密钥后，无法解密历史备份。
### 1　首次登录并打开学习台后立即备份
示例把备份放入主目录的受限目录。先确认磁盘空间。每次使用新文件名，并另行复制到异机。命令行不得开启跟踪输出。
```bash
umask 077
B="$HOME/eduloop-backups"
mkdir -p "$B"
F="$B/family-$(date +%Y%m%d-%H%M%S).bin"
python3 deploy.py backup --project eduloop --output "$F"
docker compose -p eduloop exec -T edu python manage.py verify < "$F"
```
核对返回的事件数、绿色数量和摘要。首次另行备份密钥。下面的 KEYDIR 必须换成已挂载、独立、仅管理员可读的保管目录。使用新的文件名，切勿覆盖其他密钥。
```bash
KEYDIR=/mnt/private-key-store
test -d "$KEYDIR" && test ! -e "$KEYDIR/eduloop.key" &&
  docker compose -p eduloop cp edu:/data/key "$KEYDIR/eduloop.key"
```
### 2　先演练再恢复
小备份可在管理页选择“只校验备份”，网页文件上限为 11,999,000 字节。下列命令仅用于已有同密钥、已初始化的卷。先结束作答，另外备份当前档案。F 必须指向要恢复的文件，不要误用刚导出的快照。
```bash
F="$HOME/eduloop-backups/REPLACE-WITH-FILE.bin"
docker compose -p eduloop exec -T edu python manage.py verify < "$F"
docker compose -p eduloop stop edu
docker compose -p eduloop run --rm -T --no-deps edu \
  python manage.py restore --replace < "$F"
docker compose -p eduloop up -d --wait
python3 deploy.py check --project eduloop
```
恢复会替换整个档案并使原会话、队列及外发授权失效。重新登录后核对历史、证据和扩展课程，重新审批。校验失败时不要继续覆盖。
## 05  从 v0.8 升级与回退
> 只适用于旧服务名为 edu 且使用标准命名卷的单家庭项目。升级前先在副本演练。项目名必须与旧版一致，不能凭目录名猜测。
### 1　先保护旧环境
暂停家庭使用，完成作答和核分。通过旧版管理页导出加密备份，并另存原密钥、旧目录、旧配置和旧镜像。停服制作一致的卷副本，记录快照编号。再启动旧服务并保持无人操作，供升级脚本导出和校验。
### 2　将旧配置复制到新版目录
P 和 OLD 必须替换为原项目名与旧程序绝对路径。以下命令在新 EduLoop 目录执行。新目录存在 .env 时先核对来源，不可直接覆盖。
```bash
P=eduloop
OLD=/srv/old/EduLoop
docker compose ls
docker volume inspect "${P}_study-data" --format '{{.Name}}'
test ! -e .env && install -m 600 "$OLD/.env" .env
```
在新版 .env 中添加或更新唯一一行 PUBLIC_ORIGIN=https://实际域名。不要更换原账号或数据卷。若旧版使用独立模型，需补齐费用和保留说明，见第 3 页。
### 3　升级，检查，复核
```bash
bash ../preflight.sh "$P" upgrade
umask 077
mkdir -p "$HOME/eduloop-backups"
F="$HOME/eduloop-backups/pre-rc1-$(date +%Y%m%d-%H%M%S).bin"
python3 deploy.py upgrade --project "$P" --output "$F"
python3 deploy.py check --project "$P"
```
脚本从旧服务另取快照，在新镜像临时目录中重放后再启动新版。核对升级前后的作答数、掌握证据、扩展版本和错题。如出现空库，先停服查卷名。
### 4　回退整个程序
在新目录执行 docker compose -p "$P" stop edu，保留故障卷与新增记录。使用旧镜像、旧配置和升级前卷副本恢复到独立环境，确认数据无误再切回。切勿用旧服务直接打开新版卷。升级后新增记录不会自动合并。
## 06  故障定位与日常操作
> 不要执行 docker compose down -v，不要删卷重装，不要用新 key 覆盖旧 key。故障排查只分享已脱敏的日志片段，禁止发送 .env、密钥和学生资料。
### 先确认哪一层出错
```bash
docker compose -p eduloop ps
docker compose -p eduloop logs --tail 100 edu
curl -fsS http://127.0.0.1:8791/readyz
python3 deploy.py check --project eduloop
```
### 常见情况
镜像构建失败　区分镜像仓库、Debian 软件源和 Python 依赖下载错误。先修复服务器网络或依赖来源，再执行 test。保留原版本，勿跳过测试。
容器 unhealthy　核对 .env 中的站点根地址、两套不同口令、OCR 字库、磁盘余量和卷权限。容器用户 UID 为 10001。数据卷需能写入，不要开放所有人写权限。
本机正常，HTTPS 失败　检查服务器及平板 DNS、证书链、代理目标、站点路径和网关请求体限制。代理若在其他容器，127.0.0.1 指向该容器本身，需单独设计网络。
登录后反复返回　只访问配置的 HTTPS 根地址。核对 PUBLIC_ORIGIN 的协议、域名和端口，检查时间和安全 Cookie。不要关闭 COOKIE_SECURE。
已创建卷但安装最后一步失败　先看 ps 和日志。已启动时修好 HTTPS 后直接执行 check。若只需重启已有容器，执行下面的重建命令前先确认数据卷是原卷、镜像已通过测试。
```bash
docker compose -p eduloop up -d --no-build --force-recreate --wait edu
python3 deploy.py check --project eduloop
```
### 运维周期
每天检查健康与磁盘，确认日快照已生成。每周做一次异机备份校验。升级前保留卷副本，定期在隔离环境演练恢复。口令变更后重建服务，旧会话将失效。
> 若出现未授权外发、成绩丢失、错误转绿或审核绕过，立即停用，保存故障副本。记录版本、操作时间与复现步骤，验证修复后再恢复使用。
