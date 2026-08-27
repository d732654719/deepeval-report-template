from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime
from math import isclose
from typing import Any, Mapping


SCHEMA_VERSION = "2.0.0"
METRIC_IDS = (
    "status_correctness",
    "task_completion",
    "workflow_efficiency",
    "tool_correctness",
    "geval",
    "knowledge_retention",
)
BASE_METRIC_IDS = frozenset(METRIC_IDS[:-1])
MULTI_TURN_METRIC_IDS = frozenset(METRIC_IDS)


class ReportValidationError(ValueError):
    """报告数据不满足离线报告契约。"""


@dataclass(frozen=True)
class EvaluationReport:
    """可同时驱动可读 JSON 和离线 HTML 的不可变报告模型。"""

    report_id: str
    generated_at: str
    run: dict[str, Any]
    metric_catalog: list[dict[str, Any]]
    summary: dict[str, Any]
    cases: list[dict[str, Any]]
    schema_version: str = SCHEMA_VERSION

    @classmethod
    def from_payload(
        cls,
        payload: Mapping[str, Any],
        *,
        report_id: str,
        generated_at: datetime,
    ) -> "EvaluationReport":
        """用写入器分配的标识和时间构造一次报告，不信任调用方旧标识。"""
        allowed = {
            "schema_version",
            "report_id",
            "generated_at",
            "run",
            "metric_catalog",
            "summary",
            "cases",
        }
        unknown = set(payload) - allowed
        if unknown:
            raise ReportValidationError(f"报告顶层包含未知字段：{sorted(unknown)}")

        missing = {"run", "metric_catalog", "summary", "cases"} - set(payload)
        if missing:
            raise ReportValidationError(f"报告顶层缺少字段：{sorted(missing)}")

        schema_version = payload.get("schema_version", SCHEMA_VERSION)
        if schema_version != SCHEMA_VERSION:
            raise ReportValidationError(
                f"不支持的 schema_version：{schema_version!r}，当前仅支持 {SCHEMA_VERSION}"
            )

        report = cls(
            report_id=report_id,
            generated_at=generated_at.isoformat(),
            run=deepcopy(dict(payload["run"])),
            metric_catalog=deepcopy(list(payload["metric_catalog"])),
            summary=deepcopy(dict(payload["summary"])),
            cases=deepcopy(list(payload["cases"])),
            schema_version=SCHEMA_VERSION,
        )
        validate_report(report.to_dict())
        return report

    def to_dict(self) -> dict[str, Any]:
        """按阅读顺序返回可序列化数据，保证 JSON 顶层稳定。"""
        return {
            "schema_version": self.schema_version,
            "report_id": self.report_id,
            "generated_at": self.generated_at,
            "run": deepcopy(self.run),
            "metric_catalog": deepcopy(self.metric_catalog),
            "summary": deepcopy(self.summary),
            "cases": deepcopy(self.cases),
        }


def validate_report(report: Mapping[str, Any]) -> None:
    """校验 Schema 中最关键且可由标准库可靠验证的业务不变量。"""
    if report.get("schema_version") != SCHEMA_VERSION:
        raise ReportValidationError(f"schema_version 必须是 {SCHEMA_VERSION}")
    if not isinstance(report.get("report_id"), str):
        raise ReportValidationError("report_id 必须是字符串")
    if not isinstance(report.get("generated_at"), str):
        raise ReportValidationError("generated_at 必须是 ISO 8601 字符串")

    catalog = _require_list(report, "metric_catalog")
    catalog_ids = _metric_ids(catalog, "metric_catalog")
    if catalog_ids != set(METRIC_IDS) or len(catalog) != len(METRIC_IDS):
        raise ReportValidationError("metric_catalog 必须且只能包含六个约定指标")

    cases = _require_list(report, "cases")
    case_ids: set[str] = set()
    passed = failed = errors = single_turn = multi_turn = 0
    for index, case in enumerate(cases, start=1):
        if not isinstance(case, Mapping):
            raise ReportValidationError(f"cases[{index}] 必须是对象")
        case_id = case.get("id")
        if not isinstance(case_id, str) or not case_id:
            raise ReportValidationError(f"cases[{index}].id 不能为空")
        if case_id in case_ids:
            raise ReportValidationError(f"Case id 重复：{case_id}")
        case_ids.add(case_id)

        kind = case.get("kind")
        turns = _require_list(case, "turns", context=case_id)
        metrics = _require_list(case, "metrics", context=case_id)
        ids = _metric_ids(metrics, f"Case {case_id} metrics")
        if kind == "single_turn":
            single_turn += 1
            if len(turns) != 1 or ids != BASE_METRIC_IDS or len(metrics) != 5:
                raise ReportValidationError(
                    f"单轮 Case {case_id} 必须包含 1 个 turn 和五个基础指标"
                )
        elif kind == "multi_turn":
            multi_turn += 1
            if len(turns) < 2 or ids != MULTI_TURN_METRIC_IDS or len(metrics) != 6:
                raise ReportValidationError(
                    f"多轮 Case {case_id} 必须包含至少 2 个 turn 和六个指标"
                )
        else:
            raise ReportValidationError(f"Case {case_id} 的 kind 无效：{kind!r}")

        expected_turn = 1
        for turn in turns:
            if not isinstance(turn, Mapping) or turn.get("turn_index") != expected_turn:
                raise ReportValidationError(
                    f"Case {case_id} 的 turns 必须按 1 开始连续编号"
                )
            if not isinstance(turn.get("trace"), list):
                raise ReportValidationError(f"Case {case_id} 的每个 turn 都必须包含 trace[]")
            expected_turn += 1

        metric_results: list[bool] = []
        for metric in metrics:
            score = _number(metric.get("score"), f"Case {case_id} metric score")
            threshold = _number(
                metric.get("threshold"), f"Case {case_id} metric threshold"
            )
            error = metric.get("error")
            _validate_error(error, f"Case {case_id} metric {metric.get('id')}")
            derived_passed = error is None and score >= threshold
            if metric.get("passed") is not derived_passed:
                raise ReportValidationError(
                    f"Case {case_id} 的 {metric.get('id')} passed 与 score/threshold 不一致"
                )
            metric_results.append(derived_passed)

        derived_case_passed = all(metric_results)
        status = case.get("status")
        case_error = case.get("error")
        _validate_error(case_error, f"Case {case_id}")
        if status == "passed":
            passed += 1
            if not derived_case_passed:
                raise ReportValidationError(
                    f"Case {case_id} 必须在所有适用指标均达阈值时才通过"
                )
            if case.get("passed") is not True or case_error is not None:
                raise ReportValidationError(f"Case {case_id} 的 status 与 passed 不一致")
        elif status == "failed":
            failed += 1
            if derived_case_passed or case.get("passed") is not False or case_error is not None:
                raise ReportValidationError(f"Case {case_id} 的 status 与 passed 不一致")
        elif status == "error":
            errors += 1
            if case.get("passed") is not False or case_error is None:
                raise ReportValidationError(
                    f"错误 Case {case_id} 必须包含结构化 error 且不能标记为通过"
                )
        else:
            raise ReportValidationError(f"Case {case_id} 的 status 无效：{status!r}")

    summary = report.get("summary")
    if not isinstance(summary, Mapping):
        raise ReportValidationError("summary 必须是对象")
    counts = summary.get("case_counts")
    if not isinstance(counts, Mapping):
        raise ReportValidationError("summary.case_counts 必须是对象")
    expected_counts = {
        "total": len(cases),
        "passed": passed,
        "failed": failed,
        "error": errors,
        "single_turn": single_turn,
        "multi_turn": multi_turn,
    }
    for key, expected in expected_counts.items():
        if counts.get(key) != expected:
            raise ReportValidationError(
                f"summary.case_counts.{key} 应为 {expected}，实际为 {counts.get(key)!r}"
            )

    summary_metrics = _require_list(summary, "metrics", context="summary")
    if _metric_ids(summary_metrics, "summary.metrics") != set(METRIC_IDS):
        raise ReportValidationError("summary.metrics 必须包含六个约定指标")
    for metric in summary_metrics:
        metric_id = metric.get("id")
        case_metrics = [
            case_metric
            for case in cases
            for case_metric in case["metrics"]
            if case_metric.get("id") == metric_id
        ]
        applicable = metric.get("applicable_cases")
        metric_passed = metric.get("passed_cases")
        metric_failed = metric.get("failed_cases")
        if not all(isinstance(value, int) for value in (applicable, metric_passed, metric_failed)):
            raise ReportValidationError("summary.metrics 的用例计数必须是整数")
        if metric_passed + metric_failed != applicable:
            raise ReportValidationError(
                f"summary metric {metric.get('id')} 的通过/失败数与适用数不一致"
            )
        if metric.get("available") is not (applicable > 0):
            raise ReportValidationError(
                f"summary metric {metric.get('id')} 的 available 与适用数不一致"
            )
        if metric.get("id") == "knowledge_retention" and applicable != multi_turn:
            raise ReportValidationError("Knowledge Retention 只聚合多轮 Case")
        if applicable != len(case_metrics):
            raise ReportValidationError(
                f"summary metric {metric_id} 的适用数与 Case 明细不一致"
            )
        score = _number(metric.get("score"), f"summary metric {metric_id}.score")
        expected_score = sum(
            _number(item.get("score"), f"case metric {metric_id}.score")
            for item in case_metrics
        )
        if not isclose(score, expected_score, abs_tol=0.00011):
            raise ReportValidationError(
                f"summary metric {metric_id} 的累计得分与 Case 明细不一致"
            )
        if metric.get("max_score") != applicable:
            raise ReportValidationError(
                f"summary metric {metric_id} 的满分应等于适用用例数 {applicable}"
            )

    composite = summary.get("composite")
    if not isinstance(composite, Mapping):
        raise ReportValidationError("summary.composite 必须是对象")
    expected_max = sum(metric["max_score"] for metric in summary_metrics)
    if composite.get("max_points") != expected_max:
        raise ReportValidationError(
            f"综合满分应为 {expected_max}，实际为 {composite.get('max_points')!r}"
        )
    earned = _number(composite.get("earned_points"), "composite.earned_points")
    percentage = _number(composite.get("percentage"), "composite.percentage")
    gap = _number(composite.get("gap"), "composite.gap")
    expected_earned = sum(
        _number(metric.get("score"), f"summary metric {metric.get('id')}.score")
        for metric in summary_metrics
    )
    if not isclose(earned, expected_earned, abs_tol=0.00011):
        raise ReportValidationError("composite.earned_points 与六维累计得分不一致")
    if not isclose(gap, expected_max - earned, abs_tol=0.011):
        raise ReportValidationError("composite.gap 与当前得分/满分不一致")
    if not isclose(percentage, earned / expected_max * 100, abs_tol=0.06):
        raise ReportValidationError("composite.percentage 与当前得分/满分不一致")


def _require_list(
    source: Mapping[str, Any], key: str, *, context: str | None = None
) -> list[Any]:
    value = source.get(key)
    if not isinstance(value, list):
        prefix = f"{context}." if context else ""
        raise ReportValidationError(f"{prefix}{key} 必须是数组")
    return value


def _metric_ids(metrics: list[Any], context: str) -> set[str]:
    ids: list[str] = []
    for metric in metrics:
        if not isinstance(metric, Mapping) or not isinstance(metric.get("id"), str):
            raise ReportValidationError(f"{context} 中的指标必须包含字符串 id")
        ids.append(metric["id"])
    if len(ids) != len(set(ids)):
        raise ReportValidationError(f"{context} 中存在重复指标")
    return set(ids)


def _number(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ReportValidationError(f"{name} 必须是数字")
    return float(value)


def _validate_error(error: Any, context: str) -> None:
    if error is None:
        return
    if not isinstance(error, Mapping):
        raise ReportValidationError(f"{context}.error 必须是结构化对象或 null")
    required = {"type", "category", "message"}
    missing = required - set(error)
    if missing:
        raise ReportValidationError(
            f"{context}.error 缺少字段：{sorted(missing)}"
        )
    if not all(isinstance(error[key], str) and error[key] for key in required):
        raise ReportValidationError(
            f"{context}.error 的 type/category/message 必须是非空字符串"
        )
