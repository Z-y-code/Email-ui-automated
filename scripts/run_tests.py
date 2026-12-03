"""一键执行 pytest → Allure HTML → 通知；每次运行使用独立目录。"""

import argparse
from collections import Counter
from dataclasses import asdict, replace
from datetime import datetime
import json
from pathlib import Path
import subprocess
import sys
import time
from uuid import uuid4

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from core.config_manager import ConfigManager, SUPPORTED_ENVS  # noqa: E402
from core.report_manager import ReportManager  # noqa: E402
from notification.feishu_notifier import FeishuNotifier  # noqa: E402
from notification.results import ResultSummary, TestOutcome, parse_allure_results  # noqa: E402
from notification.templates.feishu_card import build_card  # noqa: E402


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument("--env", choices=SUPPORTED_ENVS, default=None)
    result.add_argument("--browser", choices=("chromium", "firefox", "webkit"), default=None)
    result.add_argument("--headed", action="store_true")
    result.add_argument("--mode", choices=("real", "local", "unit"), default="real")
    result.add_argument("--tests", nargs="+", help="覆盖默认测试文件或目录")
    result.add_argument("--workers", type=int, default=0, help="0 为单进程")
    result.add_argument("--reruns", type=int, default=0, help="CI 默认不重试")
    result.add_argument("-m", "--mark", default=None)
    result.add_argument("-k", "--keyword", default=None)
    result.add_argument("--runs-dir", default="reports/runs")
    result.add_argument("--skip-report", action="store_true")
    notices = result.add_mutually_exclusive_group()
    notices.add_argument("--notify", action="store_true")
    notices.add_argument("--no-notify", action="store_true")
    result.add_argument("--report-url", default=None, help="已发布报告或 CI 运行页面 URL")
    return result


def exit_code(pytest_code: int, report_failed: bool) -> int:
    """测试失败优先；测试成功但要求的 HTML 失败则退出 1；通知不参与。"""
    if pytest_code:
        return pytest_code if pytest_code > 0 else 128 - pytest_code
    return 1 if report_failed else 0


def load_summary(results_dir: Path, pytest_code: int) -> tuple[ResultSummary, str]:
    runtime = None
    try:
        data = json.loads((results_dir / "execution-summary.json").read_text())
        runtime = ResultSummary(tuple(
            TestOutcome(test["name"], test["status"], tuple(test.get("owners", [])))
            for test in data["tests"]
        ), pytest_code, float(data["duration_seconds"]))
    except (OSError, ValueError, KeyError, TypeError):
        pass
    try:
        parsed = parse_allure_results(results_dir.glob("*-result.json"), pytest_code)
        if runtime is None or Counter(t.status for t in parsed.tests) == Counter(
            t.status for t in runtime.tests
        ):
            return (replace(parsed, duration_seconds=runtime.duration_seconds)
                    if runtime else parsed), "allure"
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return runtime or ResultSummary((), pytest_code), "pytest_fallback"


def command(args: argparse.Namespace, run_dir: Path, env: str, browser: str) -> list[str]:
    defaults = {
        "local": ["tests/test_login.py"],
        "unit": ["tests/unit"],
        "real": ["tests"],
    }
    invocation = [sys.executable]
    invocation += ([str(PROJECT_ROOT / "scripts/local_pytest.py")]
                   if args.mode == "local" else ["-m", "pytest"])
    invocation += args.tests or defaults[args.mode]
    invocation += [
        "-c", str(PROJECT_ROOT / "pytest.ini"),
        "--env=" + env, "--browser=" + browser,
        "--reruns=" + str(args.reruns),
        "--alluredir=" + str(run_dir / "allure-results"),
        "--junitxml=" + str(run_dir / "junit.xml"),
        "--no-notify", "-q", "--tb=short",
    ]
    if args.headed:
        invocation.append("--headed")
    if args.workers:
        invocation += ["-n", str(args.workers)]
    if args.mark:
        invocation += ["-m", args.mark]
    if args.keyword:
        invocation += ["-k", args.keyword]
    return invocation


def run_pytest(invocation: list[str], log_path: Path) -> int:
    with log_path.open("w", encoding="utf-8") as log:
        with subprocess.Popen(
            invocation, cwd=PROJECT_ROOT, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
        ) as process:
            assert process.stdout is not None
            for line in process.stdout:
                log.write(line)
                log.flush()
                print(line, end="", flush=True)
            return process.wait()


def main(argv: list[str] | None = None) -> int:
    cli = parser()
    args = cli.parse_args(argv)
    if args.workers < 0 or args.reruns < 0:
        cli.error("workers/reruns 不能为负数")
    try:
        settings = ConfigManager.load(args.env)
    except Exception as exc:
        print(f"配置加载失败: {type(exc).__name__}", file=sys.stderr)
        return 4
    browser = args.browser or settings.browser.type
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S") + "-" + uuid4().hex[:8]
    run_dir = ReportManager.resolve_path(args.runs_dir) / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    pytest_code = 3
    print(f"运行目录: {run_dir}", flush=True)
    try:
        pytest_code = run_pytest(
            command(args, run_dir, settings.env, browser), run_dir / "pytest.log",
        )
    except KeyboardInterrupt:
        pytest_code = 2
    except OSError as exc:
        print(f"pytest 启动失败: {type(exc).__name__}", file=sys.stderr)

    report: dict = {"status": "skipped"}
    if not args.skip_report:
        try:
            output = ReportManager(run_dir / "allure-results").generate(run_dir / "allure-report")
            report = {"status": "generated", "path": str(output / "index.html")}
        except Exception as exc:
            report = {"status": "failed", "error": type(exc).__name__}
            print(f"HTML 报告生成失败: {exc}", file=sys.stderr)

    summary, source = load_summary(run_dir / "allure-results", pytest_code)
    notification: dict = {"enabled": False}
    enabled = args.notify or (args.mode == "real" and settings.notification.enabled)
    if enabled and not args.no_notify:
        try:
            cfg = settings.notification
            payload = build_card(
                summary, cfg.project_name, settings.env, cfg.owners,
                args.report_url if args.report_url is not None else cfg.report_url,
                pipeline_error="Allure HTML 生成失败" if report["status"] == "failed" else "",
            )
            # 报告生成已尝试完成，子 pytest 使用 --no-notify，避免重复通知。
            delivery = FeishuNotifier(cfg).send(payload)
            notification = {"enabled": True, **asdict(delivery)}
        except Exception as exc:
            notification = {"enabled": True, "success": False, "reason": type(exc).__name__}
    final_code = exit_code(pytest_code, report["status"] == "failed")
    manifest = {
        "run_id": run_id, "mode": args.mode, "env": settings.env, "browser": browser,
        "pytest_exit_code": pytest_code, "exit_code": final_code,
        "duration_seconds": round(time.monotonic() - started, 3),
        "statistics_source": source, "total": summary.total,
        "counts": dict(Counter(t.status for t in summary.tests)),
        "pass_rate": summary.pass_rate, "report": report, "notification": notification,
    }
    (run_dir / "run-summary.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8",
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return final_code


if __name__ == "__main__":
    sys.exit(main())
