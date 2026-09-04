# deepeval-report-template

独立维护的 DeepEval 离线评测报告模板项目。业务项目负责生成评测数据；本项目只负责固定 Schema 校验、历史数据迁移和 Palm HTML 渲染，不包含 Agent 实现、测试用例、真实报告或密钥。

## 使用

```python
from deepeval_report_template import render_report
import json

evaluation_data = json.loads(open("examples/sample-evaluation.json", encoding="utf-8").read())
paths = render_report(evaluation_data, output_dir="report")
```

也可以使用 CLI：

```bash
deepeval-report --input examples/sample-evaluation.json --output report
```

`cases[].turns[].events` 可选保存模型响应、协议校验、工具结果和超时等运行事件；HTML 会把这些事件显示为折叠区。示例数据是完全脱敏的虚构内容；生成的 HTML、JSON、根目录 `report-assets/` 与真实业务数据均在 `.gitignore` 中排除。

更多信息：

- [Schema 迁移说明](docs/schema-migrations.md)
- [PyPI 发布说明](docs/publishing-to-pypi.md)
