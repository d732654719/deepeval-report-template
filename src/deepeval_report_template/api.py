from __future__ import annotations

import json
import os
import re
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from threading import Lock
from typing import Any
from uuid import uuid4

from .report_models import EvaluationReport
from .report_renderer import render_report_html
from .migration import migrate

_NAME = re.compile(r"^(?P<date>\d{4}-\d{2}-\d{2})-(?P<seq>\d{3})\.(?:json|html)$")
_LOCK = Lock()


@dataclass(frozen=True)
class ReportPaths:
    report_id: str
    json_path: Path
    html_path: Path


def _next_id(directory: Path, date: str) -> str:
    numbers = [int(m.group("seq")) for p in directory.iterdir() if (m := _NAME.match(p.name)) and m.group("date") == date]
    sequence = max(numbers, default=0) + 1
    if sequence > 999:
        raise RuntimeError(f"{date} 的报告数量已超过 999")
    return f"{date}-{sequence:03d}"


def render_report(data: dict[str, Any], *, output_dir: str | Path = "report", template: str = "palm", generated_at: datetime | None = None) -> ReportPaths:
    """校验固定 Report Schema，并输出可读 JSON 与完全离线 HTML。"""
    if template != "palm":
        raise ValueError(f"未知模板：{template}")
    timestamp = generated_at or datetime.now().astimezone()
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        raise ValueError("generated_at 必须包含时区")
    directory = Path(output_dir)
    with _LOCK:
        directory.mkdir(parents=True, exist_ok=True)
        report_id = _next_id(directory, timestamp.date().isoformat())
        document = EvaluationReport.from_payload(migrate(data), report_id=report_id, generated_at=timestamp).to_dict()
        json_text = json.dumps(document, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        html_text = render_report_html(document).rstrip() + "\n"
        package_assets = Path(__file__).with_name("report-assets")
        target_assets = directory.parent / "report-assets"
        if package_assets.exists() and not target_assets.exists():
            shutil.copytree(package_assets, target_assets)
        json_path = directory / f"{report_id}.json"
        html_path = directory / f"{report_id}.html"
        _write_pair_atomically(json_path, json_text, html_path, html_text)
        return ReportPaths(report_id, json_path, html_path)


def _write_pair_atomically(json_path: Path, json_text: str, html_path: Path, html_text: str) -> None:
    """先完成两份临时文件，再发布报告，避免留下半写入文件。"""
    suffix = uuid4().hex
    json_temp = json_path.with_name(f".{json_path.name}.{suffix}.tmp")
    html_temp = html_path.with_name(f".{html_path.name}.{suffix}.tmp")
    json_committed = False
    try:
        json_temp.write_text(json_text, encoding="utf-8", newline="\n")
        html_temp.write_text(html_text, encoding="utf-8", newline="\n")
        os.replace(json_temp, json_path)
        json_committed = True
        os.replace(html_temp, html_path)
    except Exception:
        json_temp.unlink(missing_ok=True)
        html_temp.unlink(missing_ok=True)
        if json_committed:
            json_path.unlink(missing_ok=True)
        raise
