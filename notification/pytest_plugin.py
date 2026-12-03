"""pytest 收尾通知，只在控制进程发送，并保持原始退出码。"""

from collections import Counter
from dataclasses import asdict, replace
import json
from pathlib import Path
import time
from typing import Any, Generator
from uuid import uuid4

import allure
import pytest

from core.config_manager import Settings
from core.logger import get_logger
from core.report_manager import ReportManager
from notification.feishu_notifier import FeishuNotifier
from notification.results import ResultSummary, TestOutcome, parse_allure_results
from notification.templates.feishu_card import build_card, owner_ids
from utils.path_utils import REPORTS_DIR

logger = get_logger()


class NotificationPlugin:
    def __init__(self, config: pytest.Config, settings: Settings) -> None:
        self.config = config
        self.settings = settings
        self.started = time.monotonic()
        self.outcomes: dict[str, TestOutcome] = {}
        path = config.getoption("allure_report_dir", default=None)
        self.results_dir = ReportManager.resolve_path(path) if path else None
        self.initial_files = self.snapshot()

    def snapshot(self) -> dict[Path, tuple[int, int]]:
        if self.results_dir is None:
            return {}
        return {
            p: (p.stat().st_mtime_ns, p.stat().st_size)
            for p in self.results_dir.glob("*-result.json")
        }

    @pytest.hookimpl(hookwrapper=True)
    def pytest_runtest_makereport(
        self, item: pytest.Item, call: pytest.CallInfo[Any],
    ) -> Generator[Any, Any, None]:
        outcome = yield
        report = outcome.get_result()
        marker = item.get_closest_marker("owner")
        owners = owner_ids(marker.args) if marker else []
        for owner in owners:
            report.user_properties.append(("ui_owner", owner))
            if report.when == "setup":
                allure.dynamic.label("owner", owner)

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        if report.outcome == "rerun":
            return
        owners = tuple(v for k, v in report.user_properties if k == "ui_owner")
        previous = self.outcomes.get(report.nodeid)
        status = previous.status if previous else "passed"
        if report.when == "setup":
            status = "passed"  # 新一次尝试，清除上次失败状态。
        if report.failed:
            status = "failed" if report.when == "call" else "broken"
        elif report.skipped:
            status = "skipped"
        self.outcomes[report.nodeid] = TestOutcome(
            report.nodeid, status, owners or (previous.owners if previous else ()),
        )

    @pytest.hookimpl(trylast=True)
    def pytest_sessionfinish(self, session: pytest.Session, exitstatus: int) -> None:
        if self.config.option.collectonly or hasattr(self.config, "workerinput"):
            return
        runtime = ResultSummary(
            tuple(self.outcomes.values()), int(exitstatus),
            time.monotonic() - self.started,
        )
        # 即使禁用通知也导出本次执行结果，供外部编排在生成报告后发送。
        try:
            if self.results_dir:
                self.results_dir.mkdir(parents=True, exist_ok=True)
                (self.results_dir / "execution-summary.json").write_text(json.dumps({
                    "tests": [asdict(test) for test in runtime.tests],
                    "exit_code": runtime.exit_code,
                    "duration_seconds": runtime.duration_seconds,
                }, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception as exc:
            logger.warning(f"执行摘要写入失败: {type(exc).__name__}")
        cfg = self.settings.notification
        enabled = self.config.getoption("--notify") or cfg.enabled
        if (
            not enabled or self.config.getoption("--no-notify")
        ):
            return
        try:
            summary, source = runtime, "pytest"
            try:
                changed = [
                    p for p, stamp in self.snapshot().items()
                    if self.initial_files.get(p) != stamp
                ]
                parsed = parse_allure_results(changed, int(exitstatus))
                if parsed.total == runtime.total and Counter(
                    t.status for t in parsed.tests
                ) == Counter(t.status for t in runtime.tests):
                    summary = replace(parsed, duration_seconds=runtime.duration_seconds)
                    source = "allure_current_run"
            except Exception as exc:
                logger.warning(f"Allure 通知统计降级到 pytest: {type(exc).__name__}")
            payload = build_card(
                summary, cfg.project_name, self.settings.env,
                cfg.owners, cfg.report_url,
            )
            sent = FeishuNotifier(cfg).send(payload)
            destination = self.results_dir or REPORTS_DIR / "notifications" / uuid4().hex
            destination.mkdir(parents=True, exist_ok=True)
            (destination / "notification-summary.json").write_text(json.dumps({
                "source": source,
                "pytest_exit_code": int(exitstatus),
                "total": summary.total,
                "counts": dict(Counter(t.status for t in summary.tests)),
                "pass_rate": summary.pass_rate,
                "delivery": asdict(sent),
            }, ensure_ascii=False, indent=2), encoding="utf-8")
            logger.info(f"通知处理完成: success={sent.success}, attempts={sent.attempts}")
        except Exception as exc:
            # 不改 session.exitstatus；通知、序列化或磁盘异常都不能覆盖测试结论。
            logger.warning(f"通知流程已降级: {type(exc).__name__}")
