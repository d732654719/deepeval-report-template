"""Schema 迁移入口。"""

from copy import deepcopy
from typing import Any

CURRENT_SCHEMA_VERSION = "2.0.0"


def migrate(data: dict[str, Any]) -> dict[str, Any]:
    """将 1.x 报告升级为通用的 2.0 数据契约。"""
    result = deepcopy(data)
    result.setdefault("schema_version", CURRENT_SCHEMA_VERSION)
    if result["schema_version"] in {"1.0.0", "1.1.0"}:
        _rename_metric_id(result, "refund_step_efficiency", "workflow_efficiency")
        result["schema_version"] = CURRENT_SCHEMA_VERSION
    return result


def _rename_metric_id(data: dict[str, Any], old: str, new: str) -> None:
    """在目录、汇总和 Case 明细中同步改写已弃用的指标标识。"""
    for metric in data.get("metric_catalog", []):
        if metric.get("id") == old:
            metric["id"] = new
            metric["label"] = "Workflow Efficiency"
    for metric in data.get("summary", {}).get("metrics", []):
        if metric.get("id") == old:
            metric["id"] = new
            metric["label"] = "Workflow Efficiency"
    for case in data.get("cases", []):
        for metric in case.get("metrics", []):
            if metric.get("id") == old:
                metric["id"] = new
                metric["label"] = "Workflow Efficiency"
