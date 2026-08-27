from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping


TEMPLATE_PATH = Path(__file__).with_name("report_templates") / "evaluation-report-palm.html"
REPORT_DATA_PLACEHOLDER = "__REPORT_JSON__"
PROTOTYPE_START = "/*__PROTOTYPE_REPORT_START__*/"
PROTOTYPE_END = "/*__PROTOTYPE_REPORT_END__*/"


class ReportTemplateError(RuntimeError):
    """报告模板缺失或不满足渲染约定。"""


def render_report_html(
    report: Mapping[str, Any], *, template_path: Path | None = None
) -> str:
    """把报告数据安全嵌入已确认的离线 Palm 模板。"""
    path = template_path or TEMPLATE_PATH
    try:
        template = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ReportTemplateError(f"无法读取报告模板：{path}") from exc

    start = template.find(PROTOTYPE_START)
    end = template.find(PROTOTYPE_END)
    if start < 0 or end < start:
        raise ReportTemplateError("模板缺少原型数据清理标记")
    template = template[:start] + template[end + len(PROTOTYPE_END) :]

    placeholder_count = template.count(REPORT_DATA_PLACEHOLDER)
    if placeholder_count != 1:
        raise ReportTemplateError(
            f"模板必须且只能包含一个 {REPORT_DATA_PLACEHOLDER} 占位符，实际为 {placeholder_count}"
        )

    serialized = json.dumps(
        report,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    )
    # 数据位于 script 中：转义 HTML 结束标签和 JavaScript 行分隔符，避免报告文本注入。
    serialized = (
        serialized.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )
    return template.replace(REPORT_DATA_PLACEHOLDER, serialized)
