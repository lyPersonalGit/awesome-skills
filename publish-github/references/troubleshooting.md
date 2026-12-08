# 常见故障

## gh 未安装或未登录

症状：`gh: command not found`，或 `gh auth status` 显示没有账号。

处理：

```bash
gh auth login
gh auth status
```

私有仓库和 Release 需要 `repo` 权限。如果推送或创建 Release 报 403，重新登录并带上权限：

```bash
gh auth login --scopes repo
```

## 仓库已存在

症状：`gh repo create` 提示名称已存在。

不要删除或覆盖任何东西。先和用户确认：

- 这是不是目标仓库？
- 本地历史应该作为新分支推送、合并，还是放弃？
- 已有仓库是否有必须保留的 README、许可证或 Release？

如果是空的已有仓库，添加 remote 后推送：

```bash
git remote add origin https://github.com/<owner>/<repo>.git
git push -u origin main
```

## 推送被拒（non-fast-forward）

症状：`! [rejected] main -> main (fetch first)`。

远端有本地没有的提交。先拉取并检查，再决定怎么处理：

```bash
git fetch origin
git log --oneline --graph --all -20
```

未经明确确认，不要强推 `main`。

## 文件太大

症状：超过 100 MB 被 GitHub 拒绝，或超过 50 MB 收到警告。

可选方案：

- 从提交中移除文件，并加入 `.gitignore`
- 确需保留的大文件使用 Git LFS
- 把文件挂到 Release，而不是提交进仓库

如果文件已经进入历史，只从最新提交删除还不够，必须重写历史。

## 网络与 TLS 超时

症状：`Failed to connect to github.com port 443`、`TLS handshake timeout`，或下载很慢。

- 先重试。部分网络访问 GitHub 会间歇性失败。
- 优先使用 `gh api`，不要抓网页。
- 通过 `raw.githubusercontent.com` 和 Releases API 核验附件。
- 重试也失败之前，不要把检查记为失败。
- 如果需要代理，为 `git` 和 `gh` 都配置 `HTTPS_PROXY`。

## GitHub Enterprise Server

脚本默认使用 `github.com` 的 raw 地址和 Releases 下载地址。GitHub Enterprise Server 需要：

- 用 `gh api --hostname <host>`
- 替换 raw 地址的主机
- 或跳过图片检查，改用 contents API 验证

## 标签与 Release 不一致

症状：Release 页面显示的是旧提交，或「Source code」里缺少最新的 README。

检查：

```bash
git rev-parse HEAD
git rev-parse v1.0.0^{commit}
gh api repos/<owner>/<repo>/commits/v1.0.0 --jq .sha
```

标签要在最终提交之后创建。移动已发布的标签需要强推，并得到明确确认：

```bash
git tag -f v1.0.0 <commit>
git push origin refs/tags/v1.0.0 --force
```

## README 图片 404 或返回 text/plain

- 确认路径相对于 README 文件，大小写正确。
- GitHub 会把 SVG 作为 `image/svg+xml` 返回；如果返回 `text/plain`，通常是文件不存在或路径错误。
- 私有仓库的 `raw.githubusercontent.com` 在未认证时会返回 404。改用 contents API 核验：

```bash
gh api repos/<owner>/<repo>/contents/<path>?ref=main --jq '.size'
```

- 路径中的空格必须做 URL 编码。

## Windows 换行符反复变动

症状：克隆后所有文件都显示被修改。

添加 `.gitattributes`：

```gitattributes
* text=auto eol=lf
*.png binary
*.ico binary
*.exe binary
```

然后统一规范化一次：

```bash
git add --renormalize .
```

## 无头浏览器截图失败

症状：浏览器退出但没有生成文件，或截图是空白。

- 换一个 Chromium 内核（Chrome 换成 Edge，或反过来）。
- 显式指定临时目录下的 `--user-data-dir`。
- 如果同一个配置目录已有实例在运行，部分版本会忽略 `--screenshot`。
- 窗口比屏幕大时，屏幕截图会被裁掉。改用原生窗口捕获 API（例如 Windows 的 `PrintWindow`）。
- 嵌入式 WebView 可能忽略远程调试端口，不要依赖 CDP 截应用界面。

## 二进制未签名

Windows SmartScreen 和 macOS Gatekeeper 会对未签名构建弹提示。在 README 和 Release 说明中如实写明，不要隐瞒。代码签名属于后续事项，不是发布的阻塞项。

## 密钥已经进入历史

不要先重写历史。先吊销凭据，再按 `references/privacy.md` 处理。

## Release 附件没有 digest

旧版本或部分上传方式不会返回 `digest` 字段。要么下载附件重新计算哈希，要么记录一条警告。没有真正计算过的校验和，不要声称匹配。
