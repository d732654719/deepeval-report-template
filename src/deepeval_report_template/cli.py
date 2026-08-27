from __future__ import annotations

import argparse
import json

from .api import render_report


def main() -> None:
    parser = argparse.ArgumentParser(description="生成 DeepEval 离线 Palm 报告")
    parser.add_argument("--input", required=True, help="Report Schema JSON 文件")
    parser.add_argument("--output", default="report", help="输出目录")
    args = parser.parse_args()
    paths = render_report(json.loads(open(args.input, encoding="utf-8").read()), output_dir=args.output)
    print(paths.html_path)


if __name__ == "__main__":
    main()
