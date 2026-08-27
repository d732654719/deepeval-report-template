from __future__ import annotations

import json
import re
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from .report_models import EvaluationReport
from .report_renderer import render_report_html
from .migration import migrate

_NAME = re.compile(r"^(?P<date>\d{4}-\d{2}-\d{2})-(?P<seq>\d{3})\.(?:json|html)$")


@dataclass(frozen=True)
class ReportPaths:
    report_id: str
    json_path: Path
    html_path: Path


def _next_id(directory: Path, date: str) -> str:
    numbers = [int(m.group("seq")) for p in directory.iterdir() if (m := _NAME.match(p.name)) and m.group("date") == date]
    return f"{date}-{max(numbers, default=0) + 1:03d}"


def render_report(data: dict[str, Any], *, output_dir: str | Path = "report", template: str = "palm", generated_at: datetime | None = None) -> ReportPaths:
    """校验固定 Report Schema，并输出可读 JSON 与完全离线 HTML。"""
    if template != "palm":
        raise ValueError(f"未知模板：{template}")
    timestamp = generated_at or datetime.now().astimezone()
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        raise ValueError("generated_at 必须包含时区")
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    package_assets = Path(__file__).with_name("report-assets")
    target_assets = directory.parent / "report-assets"
    if package_assets.exists() and not target_assets.exists():
        shutil.copytree(package_assets, target_assets)
    report_id = _next_id(directory, timestamp.date().isoformat())
    document = EvaluationReport.from_payload(migrate(data), report_id=report_id, generated_at=timestamp).to_dict()
    json_path = directory / f"{report_id}.json"
    html_path = directory / f"{report_id}.html"
    json_path.write_text(json.dumps(document, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    html_path.write_text(render_report_html(document).rstrip() + "\n", encoding="utf-8")
    return ReportPaths(report_id, json_path, html_path)
