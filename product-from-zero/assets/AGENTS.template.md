# <项目名>

## 状态

- 阶段：0→1 进行中 / 已交付 v1.0（进入迭代）
- 当前 Gate：
- 最近更新：<日期>
- 唯一真相：
  - 个人版：`docs/SPEC.md`、`docs/DESIGN.md`、`docs/TASKS.md`、`docs/CODING.md`
  - 发布版：`docs/PRD.md`、`docs/ARCHITECTURE.md`、`docs/DESIGN.md`、`docs/TASKS.md`、`docs/CODING.md`

## 每轮开工

1. 先读 `docs/PROJECT_STATE.md`、`docs/CODING.md`、`docs/TASKS.md`
2. 用 3–5 句话复述当前里程碑目标、完成定义、明确不做什么
3. 等我确认后再改代码

## 硬规则

- 不自行扩范围；新需求写入 `docs/BACKLOG.md`
- 每次改动跑 lint / typecheck / build（有测试就跑测试）
- 行为变化同步文档；范围变更写 `docs/CHANGELOG.md`
- 不交付 TODO、占位符、伪代码、注释掉的死代码
- 只改与本任务相关的文件
- 不提交密钥、令牌、个人数据
- 不为了通过而改测试或跳过测试

## 流程边界

- 新项目 / 新模块：调用 `/product-from-zero`
- 已有项目的迭代、优化、重构、修 bug：**不要**调用该 skill，走轻量流程
- 每个里程碑结束更新 `docs/PROJECT_STATE.md` 与 `docs/TASKS.md`
