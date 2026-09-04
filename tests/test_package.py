import json
from pathlib import Path

from deepeval_report_template import render_report
from deepeval_report_template.migration import migrate


def test_migrate_v1_preserves_data():
    result = migrate({"schema_version": "1.0.0", "cases": []})
    assert result["schema_version"] == "2.0.0"
    assert result["cases"] == []


def test_migrate_v1_renames_business_specific_metric():
    result = migrate(
        {
            "schema_version": "1.1.0",
            "metric_catalog": [{"id": "refund_step_efficiency", "label": "old"}],
            "summary": {"metrics": [{"id": "refund_step_efficiency", "label": "old"}]},
            "cases": [{"metrics": [{"id": "refund_step_efficiency", "label": "old"}]}],
        }
    )
    assert result["metric_catalog"][0]["id"] == "workflow_efficiency"
    assert result["summary"]["metrics"][0]["id"] == "workflow_efficiency"
    assert result["cases"][0]["metrics"][0]["id"] == "workflow_efficiency"


def test_sanitized_example_renders(tmp_path):
    example_path = Path(__file__).parents[1] / "examples" / "sample-evaluation.json"
    paths = render_report(json.loads(example_path.read_text(encoding="utf-8")), output_dir=tmp_path / "report")
    assert paths.json_path.exists()
    assert paths.html_path.exists()
    html = paths.html_path.read_text(encoding="utf-8")
    assert "模型调用明细" not in html
    assert "运行事件 · ${events.length} 条" in html
    assert "function renderRuntimeEvents(turn)" in html
