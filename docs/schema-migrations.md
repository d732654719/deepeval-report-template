# Schema 版本迁移

`deepeval-report-template` 在写入 JSON 和渲染 HTML 前都会调用 `migrate()`。调用方应始终提供完整的 `run`、`metric_catalog`、`summary` 和 `cases`，而不应依赖迁移来补齐缺失业务字段。

## 1.x → 2.0.0

2.0.0 将模板从退款场景中抽离，唯一的结构性变更是把指标标识 `refund_step_efficiency` 改为 `workflow_efficiency`，并同步把其显示名称改为 `Workflow Efficiency`。迁移覆盖指标目录、汇总指标和每个 Case 的指标明细；其他字段保持原值。

升级后请使用包内 `evaluation-report-schema.json` 重新校验数据。`migration.py` 只支持 1.0.0、1.1.0 和当前版本；未知未来版本不会被降级或静默改写。
