"""生成 Allure 报告；--clean 重建 HTML，--archive-results 归档原始结果。"""

import argparse
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from core.report_manager import ReportError, ReportManager  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", default="reports/allure-results")
    parser.add_argument("--output", default="reports/allure-report")
    parser.add_argument("--clean", action="store_true", help="重建 HTML 输出目录")
    parser.add_argument("--open", action="store_true", help="生成后启动本地报告服务")
    parser.add_argument(
        "--archive-results", action="store_true",
        help="仅归档旧原始结果并创建空目录，不生成 HTML",
    )
    args = parser.parse_args()
    if args.archive_results and (args.open or args.clean):
        parser.error("--archive-results 不能与 --open/--clean 同时使用")
    manager = ReportManager(args.results)
    try:
        if args.archive_results:
            archived = manager.archive_results()
            print(f"旧结果已归档: {archived}" if archived else "结果目录已就绪，无旧结果")
            return 0
        output = manager.generate(args.output, clean=args.clean)
        print(f"Allure 报告已生成: {output / 'index.html'}")
        if args.open:
            manager.open_report(output)
    except (ReportError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
