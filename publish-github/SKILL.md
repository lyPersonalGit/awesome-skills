---
name: publish-github
description: 把本地项目端到端发布到 GitHub：发布前检查密钥与仓库卫生、准备干净副本、初始化 Git、创建仓库、推送、打标签、发布带附件的 Release，并核验线上结果。当用户要求发布、上传或推送项目到 GitHub，创建新仓库，开源代码库，发布版本，给 Release 上传安装包或二进制文件，或者询问已发布仓库、README、Release 为什么不对时使用。触发词：发布到 GitHub、上传项目、新建仓库、开源、发 Release、上传安装包、推送代码到 GitHub、发布版本.
license: MIT
compatibility: 需要 git、已登录且具备 repo 权限的 GitHub CLI（gh）、Python 3.9+（用于辅助脚本），以及访问 github.com 的网络。脚本支持 Windows、macOS 和 Linux。
metadata:
  pattern: pipeline
  composes: inversion,reviewer,generator
  version: "1.0.0"
  author: liyi
---

# 把项目发布到 GitHub

你执行的是一条发布流水线，不是一次性的 `git push`。整条流水线有四个硬门禁（A-D）。门禁意味着必须停下：汇报发现的问题，请用户确认，然后结束本轮。用户没有回答之前，不要进入下一阶段。

## 为什么要有门禁

发布基本不可逆。公开仓库会被搜索引擎索引、被 fork 克隆，Git 历史会保留已删除的文件，密钥一旦泄露，删掉文件也无法挽回。多问一句确认，比事后清理公开泄露便宜得多。

## 不可妥协的规则

- 不知道的信息要问。不要擅自编造仓库名、所有者、可见性、许可证、版权人或提交身份。
- 公开可见性、许可证和提交身份必须在门禁 C 明确确认。
- 不要打印、提交或保存任何 token。使用已有的 `gh` 登录。
- 不要强推 `main`。移动已发布的标签必须得到明确确认。
- 截图和演示数据必须脱敏。用户真实数据目录视为只读。
- 如果密钥已经推送，立即停止，按 `references/privacy.md` 的应急流程处理，再处理其他事情。

## 阶段 0 - 信息收集（门禁 A）

一次性收集流水线需要的全部事实，避免后续阶段靠猜。

先检查环境：

```bash
git --version
gh --version
gh auth status
python --version
```

然后填写这张表。如果用户已经说明过某项，就复述确认；只问缺失或含糊的部分。

| 字段 | 需要收集 | 说明 |
| --- | --- | --- |
| 源码 | 项目的绝对路径 | 默认使用当前目录 |
| 仓库 | `owner/name` | 必须是当前登录账号或有写权限的组织 |
| 可见性 | public 或 private | 公开基本等于永久 |
| 许可证 | SPDX 标识和版权人 | 私有仓库可以选 `none`；公开仓库没有许可证就不算开源 |
| 提交身份 | 提交者姓名和邮箱 | 公开仓库建议使用 `ID+username@users.noreply.github.com` |
| 排除项 | 内部文档、测试数据、大文件、隐私数据 | 必须明确问；内部计划常放在 `docs/` |
| Release | 版本号/标签、标题、附件、更新要点 | 标签通常是 `v<version>` |
| README | 保留、重写，还是补视觉素材 | 需要视觉设计时可使用 `beautify-github-readme` |

检查目标仓库是否已存在：

```bash
gh api repos/<owner>/<repo> --silent
```

- `404`：正常，这是一个新仓库。
- `200`：仓库已存在。停下来确认这是否是目标仓库，以及要推送分支、合并还是放弃。不要假设已有仓库可以随便覆盖。

**在门禁 A 停下。** 把表格交给用户，等待确认或修正。

## 阶段 1 - 暂存与预检（门禁 B）

当项目包含构建产物、本地配置、生成文件或内部笔记时，从一个干净的暂存副本发布。只有在目录已经整理干净时，才允许原地发布。

1. 在工作区之外创建暂存副本，或确认当前目录就是暂存目录。如果项目位于更大仓库的子目录中，把该子目录作为仓库根目录暂存，不要发布整个 monorepo。
2. 运行确定性检查：

```bash
python scripts/preflight.py --root <stage>
```

3. 修复所有 `阻塞` 项。逐条向用户说明 `警告`；涉及密钥的发现绝不能默默放过。
4. 确认 `.gitignore` 覆盖依赖、构建产物、缓存、数据库和本地环境文件。
5. 添加 `.gitattributes`（`* text=auto eol=lf`，标记二进制文件），避免 Windows 换行符反复变动。
6. 确认 `LICENSE` 与所选许可证一致，清单文件带有 `license` 和 `repository` 元数据。
7. 删除仅内部使用的文档：计划、事故记录、客户数据、凭据、会议记录。

预检脚本只检查 Git 实际会提交的文件，因此被忽略的构建产物不会制造噪音。

**如果仍有阻塞项，或用户尚未确认警告，在门禁 B 停下。**

## 阶段 2 - README 与视觉素材

- 如果安装了 `beautify-github-readme`，且用户需要视觉设计，加载它；否则按 `references/checklist.md` 检查。
- 截图：让应用连接隔离的演示数据库或一次性配置目录。发布前检查真实应用名、文件路径、通知内容、邮箱、头像和许可证密钥。
- 结论要可验证：实测过的系统版本、安装步骤、已知限制。不要给没测过的平台加徽章。
- 记录每个本地图片路径，阶段 6 会在线核验。

拍摄或发布截图前，先读 `references/privacy.md`。

## 阶段 3 - 初始化与提交

```bash
cd <stage>
git init -b main
git config user.name "<name>"
git config user.email "<email>"
git add -A
git status --short
git ls-files
git commit -m "Initial public release: <project> <version>"
```

- 使用仓库级身份，不要修改用户的全局 Git 配置。
- 提交前检查 `git ls-files`。如果出现密钥、数据库、构建产物或个人文件，修正 `.gitignore`、取消暂存并重新运行预检。
- 未经明确确认，不要改写历史。

## 阶段 4 - 创建远端并推送（门禁 C）

**先停在门禁 C。** 用一小段话再次确认公开信息：可见性、许可证、提交身份和排除项。公开可见性基本不可逆：fork、缓存和搜索索引会在删除后继续存在。得到明确确认后再运行：

```bash
gh auth setup-git
gh repo create <owner>/<repo> --public --source . --remote origin --push --description "<一句话描述>"
gh repo edit <owner>/<repo> --add-topic <topic1,topic2,...>
```

- 私有仓库把 `--public` 换成 `--private`。
- 如果仓库已存在，不要运行 `gh repo create`。先确认 remote 和历史处理策略，再推送。
- 现在就补描述和 topics。空描述会让新仓库看起来像弃坑项目。

## 阶段 5 - 标签与 Release

最终提交完成后再打标签，保证 Release 的源码和用户看到的一致：

```bash
git tag -a v<version> -m "<project> <version>"
git push origin v<version>
```

更新说明写入文件，不要塞进一行 shell 字符串：

```bash
gh release create v<version> <asset1> <asset2> \
  --repo <owner>/<repo> \
  --title "<project> <version>" \
  --notes-file <notes.md>
```

- 从 `assets/release-notes-template.md` 开始写。
- 为每个上传的附件计算并记录 SHA256。
- 如实说明签名状态。未签名的 Windows 安装包会触发 SmartScreen；未签名的 macOS 应用会触发 Gatekeeper。
- 标签错了要在公布前修好。移动已发布的标签必须得到明确确认。

## 阶段 6 - 核验线上结果（门禁 D）

```bash
python scripts/verify_release.py --repo <owner>/<repo> --tag v<version> --ref main \
  --expect-license <SPDX> --asset <asset> --root <stage> --require-tag-at-ref
```

脚本检查：

- 仓库可见性、许可证识别、描述和 topics
- 提交作者，以及标签是否指向发布分支
- Release 是否存在、附件是否已上传、大小和 SHA256 是否一致
- README 图片是否能在线访问：公开仓库看 Content-Type，私有仓库走 contents API
- 是否有不该跟踪的路径：构建产物、密钥、内部文件

任何一项失败都不要宣布成功。修复、推送、重新运行。如果是 GitHub 响应慢导致失败，先重试再记录失败。

**在门禁 D 停下**，直到表格全部通过，或用户明确接受某个已记录在案的例外。

## 阶段 7 - 报告与清理

使用 `assets/report-template.md`，包含：

- 仓库地址、Release 地址、可见性、许可证
- 标签和提交
- 附件大小与 SHA256
- 核验表
- 注意事项和后续事项

清理：

- 停止演示实例。确认不是用户的数据后，删除演示数据库、临时浏览器配置和暂存目录。
- 确认真实数据目录的时间戳在截图期间没有变化。
- 永远不要删除用户的源码树或 Git 历史。

## 故障处理

遇到 `gh` 认证或权限、已有仓库、大文件、网络与 TLS 超时、标签与 Release 不一致、换行符、无头浏览器截图失败、私有仓库图片核验等问题，读 `references/troubleshooting.md`。

## 参考资料

- `references/checklist.md` - 分阶段检查清单和严重级别定义
- `references/privacy.md` - 防泄露、截图脱敏、泄露应急
- `references/troubleshooting.md` - 症状、原因和修复
- `assets/release-notes-template.md` - Release 更新说明模板
- `assets/report-template.md` - 发布报告模板
