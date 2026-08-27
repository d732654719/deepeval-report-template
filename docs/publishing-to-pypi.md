# PyPI 发布说明

发布前先确认仓库中没有生成报告、真实评测数据、`.env`、API Key 或业务项目源码。

```bash
python -m pip install --upgrade build twine
python -m build
python -m twine check dist/*
python -m twine upload --repository testpypi dist/*
```

在 TestPyPI 中安装并验证 CLI 后，再上传正式 PyPI。PyPI 凭证应通过本地密钥环或 CI 的受保护变量提供，不要写入仓库、示例文件或报告 JSON。
