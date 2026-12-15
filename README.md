# 拾阶 EduLoop

面向河南许昌单家庭的数学、英语学习助手。当前为 1.0.0-rc.1，按人教版数学和湘鲁版英语的六年级主题组织，含小学综合练习、小升初模拟、延迟复测、错题诊断和家长审核。

**使用范围**　建议在家庭私有网络的隔离环境用合成记录试用。教材目录、中文实卷、真实模型和目标设备仍需核验。请勿将真实学生信息、题目照片、语音、数据库、密钥或备份提交到本仓库或问题区。

## 快速开始

采用 Python 3.12、Docker Engine、Compose v2 和独立 HTTPS 域名。通过 Git 克隆后直接从仓库根目录执行以下预检，跳过 SOP 的解压步骤。

```bash
sha256sum -c KIT-SHA256SUMS
bash preflight.sh eduloop new
cd EduLoop
python3 deploy.py verify
```

全新服务器接着执行 [操作手册第 2 页](EduLoop-RC1-SOP.md)。已有学习档案请先阅读第 5 页，使用原项目名和原数据卷，避免创建空卷。原始发布包内的 SHA256SUMS 和 KIT-SHA256SUMS 只覆盖 RC1 部署文件，仓库附加的验证脚本独立维护。

| 文件 | 用途 |
|---|---|
| [PDF 操作手册](EduLoop-RC1-SOP.pdf) | 打印和交接 |
| [上线与恢复](EduLoop/PRODUCTION.md) | 站点、备份、恢复与检查 |
| [程序说明](EduLoop/README.md) | 学习流程、模型配置和课程扩展 |
| [产品需求](EduLoop/PRD.md) | 验收规则 |
| [验收追踪](EduLoop/ACCEPTANCE.md) | 已测场景和未完成项 |

## 验证

在安装 Node.js、OpenSSL、英文 Tesseract 和 requirements.lock 所列依赖的 Linux 开发环境运行 `bash ci/check.sh`。脚本使用一次性目录，不会加载家庭服务器的 .env。课程内容和平台代码在 EduLoop 目录，扩展年级从家长的课程包页面导入。

附加脚本 `ci/chinese.py` 使用 Noto CJK 字体和简体中文识别字库检查合成印刷题。`ci/tablet.py` 需要 Playwright、Chromium，以两个独立会话检查审批、横竖屏、断线和刷新。视口模拟不能替代设备验收。

GitHub Actions 配置仅用于测试，不接入生产数据、不推送镜像，不自动发布到家庭服务器。后端需要常驻服务和持久化存储。
