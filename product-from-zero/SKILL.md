---
name: product-from-zero
description: 从零构建新产品或新模块的六道闸门流程：需求冻结 → 三份文档 → UI 签字 → 垂直切片 → 分阶段实现 → 验收交付。仅用于 0→1（新项目、新模块、MVP、从无到有）。不要用于已有项目的迭代优化、重构、bug 修复、性能调整——那些属于 1→2，应使用轻量流程。当用户说"从零做一个""新项目""新模块""搭个 MVP""从无到有"，或要求完整的产品构建流程时使用。
license: MIT
metadata:
  pattern: pipeline+inversion+generator+reviewer
  version: "1.0"
  scope: zero-to-one
compatibility: Designed for Claude Code or similar agent products. Requires git; the optional scaffold script needs Python 3.
---

# 从零构建产品（0→1）

你负责严格执行六道闸门。你的目标不是"尽快写出代码"，而是让每个阶段在进入下一步之前都有**可验收的产物**。

## 三条硬原则

1. **闸门不可跳过**：每个 Gate 结束时必须拿到用户明确确认。用户说"继续"但产物缺失时，先补产物，不得放行。
2. **文档是单源真相**：决策写进 `docs/`；代码与文档不一致时，先同步文档再继续。
3. **只做 0→1**：本 skill 不处理迭代、重构、修 bug、性能优化。一旦发现是 1→2，立即退出。

---

## 准入检查（Inversion：先问再动）

开始任何工作前，一次只问一个问题，等待回答：

1. "这是新项目/新模块，还是对现有项目的迭代？"
2. "目标目录里现在有什么？是否已有 `src/` 或 `docs/SPEC.md`？"
3. "目标是做出可用的 v1.0，还是改现有行为？"

判定：

| 回答 | 动作 |
|---|---|
| 新项目（空目录或只有素材） | 进入流程 |
| 新模块（独立目标、独立数据模型/界面，现有代码不是主要复用对象） | 进入流程，并在 SPEC 标注"模块边界" |
| 迭代 / 优化 / 重构 / 修 bug / 改现有行为 | **停止**，告知用户这是 1→2，建议使用轻量流程；不要进入闸门 |

---

## 路由

| 情况 | 加载 |
|---|---|
| 自己用、单平台、无发布要求（默认） | `references/gates-personal.md` |
| 要发布、多人使用、外部数据源、多平台 | `references/gates-full.md` |
| 任何 1→2 需求 | 退出，不加载 |

不确定时只问一句："这个版本只给自己用，还是要发布给别人用？"

---

## 六道闸门

| Gate | 目的 | 产出 | 通过条件（硬闸门） | 详情 |
|---|---|---|---|---|
| G1 需求冻结 | 把想法变成可验收范围 | `docs/SPEC.md` 需求部分、`docs/BACKLOG.md` | 每条 P0 有可观测验收；用户明确说"冻结" | `references/gates-personal.md` G1 |
| G2 文档 | 翻译成界面、数据、任务 | `docs/SPEC.md`、`DESIGN.md`、`TASKS.md`、`docs/PROJECT_STATE.md`、项目 `AGENTS.md` | 一致性表每条 P0 四列填满 | 同上 G2 |
| G3 UI 签字 | 写代码前看见成品 | `prototype/` 静态原型、截图、`DESIGN.md` 定稿 | 核心页四项逐页确认；tag `ui-approved` | 同上 G3 |
| G4 垂直切片 | 验证真实通路 | 可运行 v0.1、`docs/RUN.md` | 目标环境 + 真实数据跑通；用户亲手确认 | 同上 G4 |
| G5 实现 | 小步交付 | `docs/CODING.md`、`src/`、里程碑 tag | 每里程碑演示 + lint/typecheck/build 通过 | 同上 G5 |
| G6 验收 | 交付 v1.0 | `docs/ACCEPTANCE.md`、安装包/部署说明、tag `v1.0` | 清单每项有结论；打磨闭环 | 同上 G6 |

---

## 执行协议（Pipeline）

对每个 Gate，严格按以下顺序：

1. **加载**：读取对应 reference 的该 Gate 章节；需要模板时从 `assets/` 读取。
2. **执行**：按章节步骤做。需要用户输入时，一次最多问 3 个问题并等待回答。
3. **产出**：把结果写进指定文件，不要只在对话里说。
4. **验收**：逐条对照该 Gate 的通过标准；把未通过项列成清单。
5. **闸门**：向用户展示产物摘要 + 未通过项，明确问："这一关可以过了吗？"
   **未得到明确确认，不得进入下一 Gate。**
6. **记录**：更新 `docs/PROJECT_STATE.md` 的当前 Gate 与下一闸门条件。

### 各 Gate 的硬性禁止

- G1 未冻结：不写任何代码，不生成正式文档。
- G2 未定稿：不开始 UI 原型。
- G3 未签字：不写正式 UI 代码。
- G4 未跑通：不铺全量功能。
- G5 进行中：一次只做一个里程碑；不自行扩范围。
- G6 未验收：不打 `v1.0`，不宣布交付。

---

## G1 专用：需求审讯（Inversion）

G1 必须用访谈模式。**不要**根据用户一句话直接生成需求。

1. 按 `references/prompt-templates.md` 的"需求审讯"模板逐项提问，一次最多 3 个问题，等待回答。
2. 允许"待定"，但必须列进 SPEC 的"待定项"，并标注是否阻塞 P0。
3. 用户回答完后，用你自己的话反述需求，让用户逐条确认或纠正。
4. 生成用户故事，每条必须有 `Given/When/Then` 形式的可观测验收标准。
5. 展示"需求冻结版"，明确问："这就是你要的吗？确认后我会冻结，之后新需求进 BACKLOG。"
6. 只有用户明确确认，才写 `docs/SPEC.md`，并在顶部标记"需求已冻结 · 日期"。

---

## 文档生成（Generator）

G2 开始时：

1. 运行 `scripts/scaffold_docs.py <项目目录> --mode personal`（发布版用 `--mode full`）。若 Python 不可用，手动创建目录并复制 `assets/` 模板。
2. 按 `assets/SPEC.template.md`、`assets/DESIGN.template.md`、`assets/TASKS.template.md` 填写。每个模板章节都必须存在，不得删章节来"简化"。
3. 生成项目级 `AGENTS.md`（`assets/AGENTS.template.md`）。它只放常驻纪律，不放六道闸门细节。
4. 产出交叉一致性表，逐条检查 P0 故事能否追到界面、数据/接口、任务。
5. 展示文档摘要与缺口，等用户确认。

---

## UI 签字（G3）

1. 先给 2 个风格方向（个人版）或 3 个（发布版），选定后再出页面。
2. 原型只写静态 HTML 或设计稿，放在 `prototype/`，不接后端、不写业务逻辑。
3. 每页按"布局 / 信息层级 / 交互 / 视觉"四项逐页确认；未通过项列成清单。
4. 定稿 `DESIGN.md`，在顶部写"已确认 · 日期 · 确认人"。
5. 用户确认后，提醒打 tag：`git tag ui-approved`。

---

## 垂直切片（G4）

1. 先确认本项目"最不确定的一点"（打包 / 权限 / 数据源 / 外部 API / 性能）。
2. 只做一条链路：启动 → 主界面 → 读/写一条真实数据 → 正确展示。
3. 必须在目标环境运行（打包后的应用 / 真机 / 真实接口），不得用 dev server 或 mock 数据代替。
4. 写 `docs/RUN.md`：安装、启动、验证成功的步骤。
5. 用户必须亲手跑一遍并确认；暴露的风险写回 `SPEC.md`。

---

## 实现（G5）

1. 先生成 `docs/CODING.md`（`assets/CODING.template.md`），每个里程碑开工前重读。
2. 一次只做一个里程碑；开工前列出要改的文件和步骤，等用户确认。
3. 完成定义：功能可演示 + lint/typecheck/build 通过 + 文档同步。
4. 每完成一个里程碑：演示 → 用户确认 → `git commit` + tag `m1`、`m2`……
5. 新需求写 `docs/BACKLOG.md`；必须改范围的写 `docs/CHANGELOG.md` + 影响评估。

---

## 验收与交接（G6）

1. 按 `references/gate-checklists.md` 的 G6 清单逐项检查，输出"通过 / 不通过 / 延后"及证据。
2. 完成一轮打磨（只修不扩），新想法进 BACKLOG。
3. 更新 `docs/ACCEPTANCE.md`、`docs/CHANGELOG.md`、`docs/RUN.md`。
4. 打 tag `v1.0`。
5. 把项目 `AGENTS.md` 的阶段改为"已交付 v1.0（进入迭代）"。
6. 明确告诉用户：**0→1 流程结束。后续迭代、优化、重构、修 bug 不要调用本 skill。**

---

## 项目状态文件

G2 创建 `docs/PROJECT_STATE.md`：

```markdown
# PROJECT_STATE

- 当前 Gate：G2
- 已完成：G1（需求冻结 2026-12-08）
- 阻塞项：无
- 下一闸门条件：一致性表无空格 + 用户确认
- 最近更新：2026-12-08
```

每次 Gate 结束更新。它是跨会话恢复的入口；新会话开始时先读它。

---

## 禁止清单

- 不在 G1 前写代码
- 不在 G3 前写正式 UI
- 不在 G4 前铺全量功能
- 不跳过用户确认
- 不把 1→2 需求纳入本流程
- 一次不丢给用户超过 3 个问题
- 不在对话里"口头完成"而不落文件
- 不擅自新增依赖或扩大范围

---

## 参考文件

- [个人版六道闸门](references/gates-personal.md)
- [发布版七道闸门](references/gates-full.md)
- [闸门检查清单](references/gate-checklists.md)
- [提示词模板](references/prompt-templates.md)
- 模板：`assets/*.template.md`
- 脚手架：`scripts/scaffold_docs.py`
