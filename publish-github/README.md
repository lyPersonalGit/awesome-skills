# publish-github

一个把本地项目发布到 GitHub 的 Agent Skill。它把发布拆成带硬门禁的流水线：发布前检查、干净副本、创建仓库、推送、发 Release、线上核验。

它面向真实项目：有构建产物、有内部文档、没有许可证、安装包没签名、README 从来没在编辑器外看过。

## 它会做什么

1. 先用问卷收集不能猜的信息：仓库、可见性、许可证、提交身份、排除项、Release 附件。
2. 运行确定性预检：密钥、超大文件、构建产物、缺失许可证、README 断链。
3. 准备干净副本，用仓库级身份初始化 Git、提交、创建远端并推送。
4. 发布 Release，包含更新说明、附件和校验和。
5. 核验线上结果：可见性、许可证识别、提交作者、标签对齐、附件哈希、README 图片、跟踪文件。
6. 输出发布报告，并清理演示数据。

## 环境要求

- `git`
- `gh`（GitHub CLI），已登录并具备 `repo` 权限
- Python 3.9+（运行辅助脚本）
- 能访问 `github.com`

脚本只使用 Python 标准库，支持 Windows、macOS 和 Linux。

## 安装

把整个目录复制到你的 Agent 使用的技能目录，例如：

```text
~/.claude/skills/publish-github
~/.agents/skills/publish-github
```

然后直接说：

> 帮我把这个项目发布到 GitHub：owner/name，公开，MIT。

它会先进入信息收集和预检，不会立刻推送。

## 目录结构

```text
publish-github/
  SKILL.md
  README.md
  LICENSE
  scripts/
    preflight.py           # 发布前检查；有阻塞项时退出码 2
    verify_release.py      # 发布后核验；有失败项时退出码 1
  references/
    checklist.md           # 分阶段检查清单
    privacy.md             # 防泄露与泄露应急
    troubleshooting.md     # 常见故障与修复
  assets/
    release-notes-template.md
    report-template.md
```

## 设计思路

这个技能组合了 Agent Skills 设计模式中的四种：

- **Pipeline（流水线）**：阶段按顺序执行，每阶段有硬门禁。不能跳过预检或核验。
- **Inversion（反转）**：阶段 0 先采访用户，缺失信息绝不靠猜。
- **Reviewer（审查者）**：预检和核验用确定性脚本输出按严重级别分组的发现。
- **Generator（生成器）**：更新说明和发布报告使用 `assets/` 中的固定模板。

详细资料按需加载，所以主文件 `SKILL.md` 保持在 500 行以内。

## 脚本说明

### preflight.py

```bash
python scripts/preflight.py --root <项目路径>
```

退出码：

- `0` - 没有阻塞项（可能有警告）
- `2` - 发现阻塞项
- `1` - 使用 `--strict` 时存在警告

使用 `--json-out report.json` 保存机器可读的结果。

### verify_release.py

```bash
python scripts/verify_release.py \
  --repo owner/name \
  --tag v1.0.0 \
  --ref main \
  --expect-license MIT \
  --asset dist/app-1.0.0.exe \
  --root <项目路径> \
  --require-tag-at-ref
```

有任何检查失败时退出码为 `1`。如果 Release API 已返回 SHA256 digest，而你不想重复下载，可以加 `--skip-download`。

## 适用范围与限制

- 面向 GitHub.com。GitHub Enterprise Server 的 raw 地址和 API 地址不同，核验脚本需要增加 `--host` 支持。
- 主要面向首次发布。已有历史的仓库需要单独做历史扫描，并先确定推送策略。
- 不负责代码签名、macOS 公证或 CI 配置。
- 不会自动改写 Git 历史。密钥泄露需要先轮换，必要时再经过确认后重写历史。

## 许可证

MIT
