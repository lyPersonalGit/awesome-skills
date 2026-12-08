# product-from-zero

从 0 到 1 构建新产品或新模块的 Agent Skill。核心是六道闸门：

**需求冻结 → 三份文档 → UI 签字 → 垂直切片 → 分阶段实现 → 验收交付**

只用于 0→1。已有项目的迭代、优化、重构、修 bug 属于 1→2，不要用这个 skill。

## 目录结构

```
product-from-zero/
├── SKILL.md                    # 入口：准入检查、闸门摘要、执行协议
├── references/
│   ├── gates-personal.md       # 个人版六道闸门（默认）
│   ├── gates-full.md           # 发布版七道闸门
│   ├── gate-checklists.md      # 每道闸门的检查清单
│   └── prompt-templates.md     # 11 个交互模板
├── assets/                     # 文档模板（SPEC/PRD/ARCH/DESIGN/TASKS/...）
└── scripts/
    └── scaffold_docs.py        # 一键创建 docs/ 与 AGENTS.md
```

## 安装到 Claude Code

把整个 `product-from-zero` 目录复制到用户级 skills 目录：

```bash
cp -r "C:/Users/liyi/Desktop/product-from-zero" "C:/Users/liyi/.claude/skills/"
```

Windows PowerShell 等价写法：

```powershell
Copy-Item -Recurse "C:\Users\liyi\Desktop\product-from-zero" "$env:USERPROFILE\.claude\skills\"
```

安装后重启会话，用 `/product-from-zero` 调用。

> 只放在 Desktop 时，Claude Code 不会自动发现它；Desktop 版本适合审阅和修改。

## 使用方式

1. 新建或进入一个空项目目录。
2. 调用 `/product-from-zero`。
3. Skill 会先做准入检查，确认是 0→1 而不是 1→2。
4. 默认走个人版六道闸门；如果要做发布版，告诉它"要发布给别人用"。

## 脚手架

```bash
python scripts/scaffold_docs.py <项目目录> --mode personal
python scripts/scaffold_docs.py <项目目录> --mode full
```

- 创建 `docs/`、`prototype/`、`references/`
- 复制模板到 `docs/`
- 生成项目级 `AGENTS.md`
- 默认不覆盖已存在文件；需要覆盖时加 `--force`

## 设计模式

本 skill 组合了四种模式：

- **Pipeline**：六道闸门，每道有硬闸门，不可跳过
- **Inversion**：G1 先访谈再产出，不根据一句话直接生成需求
- **Generator**：`assets/` 模板保证文档结构一致
- **Reviewer**：`references/gate-checklists.md` 统一验收标准

## 维护

- 改流程：编辑 `references/gates-personal.md` / `gates-full.md`
- 改检查项：编辑 `references/gate-checklists.md`
- 改文档结构：编辑 `assets/*.template.md`
- 改 SKILL.md 后，保持 `description` 里的"仅用于 0→1"边界不变
