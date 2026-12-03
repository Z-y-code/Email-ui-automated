# -*- coding: utf-8 -*-
"""验证真实 fixture 的失败取证、取证降级及资源释放。

运行：.venv/bin/python scripts/verify_phase54.py
包含故意失败的测试：内部 pytest 退出码 1 为预期；验证器通过时退出 0。
"""

import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from typing import Any, Generator
from zipfile import ZipFile

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import pytest  # noqa: E402

from core.browser_manager import BrowserManager  # noqa: E402
from scripts.verify_phase53 import LOCAL_ACCOUNTS, LocalSite  # noqa: E402


FAULT_TESTS = '''import pytest
from core.screenshot_manager import ScreenshotManager


def test_call_failure(login_page, home_page, account):
    login_page.open()
    login_page.login(account.username, account.password)
    home_page.wait_until_loaded()
    raise AssertionError("PHASE54_CALL_FAILURE")


@pytest.fixture
def broken_setup(login_page):
    login_page.open()
    raise RuntimeError("PHASE54_SETUP_FAILURE")


def test_setup_failure(broken_setup):
    raise AssertionError("must not reach body")


@pytest.fixture
def broken_png(monkeypatch):
    def fail(*args, **kwargs):
        raise OSError("PHASE54_PNG_UNAVAILABLE")
    monkeypatch.setattr(ScreenshotManager, "capture_png", fail)


def test_png_failure(login_page, broken_png):
    login_page.open()
    raise AssertionError("PHASE54_DEGRADED_FAILURE")
'''

EXPECTED_FAILURES = {
    "test_call_failure": ("call", "PHASE54_CALL_FAILURE"),
    "test_setup_failure": ("setup", "PHASE54_SETUP_FAILURE"),
    "test_png_failure": ("call", "PHASE54_DEGRADED_FAILURE"),
}


class CaptureObserver:
    """收集完成后注册，包裹项目的报告钩子，在实际取证之后检查。"""

    def __init__(self, audit: "EvidenceAudit") -> None:
        self.audit = audit

    @pytest.hookimpl(hookwrapper=True, tryfirst=True)
    def pytest_runtest_makereport(
        self, item: pytest.Item, call: pytest.CallInfo[Any],
    ) -> Generator[Any, Any, None]:
        outcome = yield
        self.audit.inspect_report(item, outcome.get_result())


class EvidenceAudit:
    """在报告发送时检查证据，此时 setup/call 的 fixture 尚未销毁。"""

    def __init__(self) -> None:
        self.items: dict[str, pytest.Item] = {}
        self.state_key: Any = None
        self.failures: dict[str, str] = {}
        self.records: list[dict[str, Any]] = []
        self.problems: list[str] = []

    def pytest_collection_modifyitems(
        self, config: pytest.Config, items: list[pytest.Item],
    ) -> None:
        self.items = {item.nodeid: item for item in items}
        for plugin in config.pluginmanager.get_plugins():
            filename = getattr(plugin, "__file__", None)
            if filename and Path(filename).resolve() == (
                PROJECT_ROOT / "tests/conftest.py"
            ).resolve():
                self.state_key = plugin.TEST_STATE_KEY
                break
        if self.state_key is None:
            self.problems.append("未加载实际 tests/conftest.py")

    @staticmethod
    def evidence(test_name: str) -> dict[str, list[Path]]:
        return {
            kind: list((PROJECT_ROOT / "screenshots" / kind).glob(
                f"*/{test_name}/*"
            ))
            for kind in ("png", "html", "trace")
        }

    def pytest_collection_finish(self, session: pytest.Session) -> None:
        session.config.pluginmanager.register(
            CaptureObserver(self), "phase54-capture-observer",
        )

    def inspect_report(self, item: pytest.Item, report: pytest.TestReport) -> None:
        if self.state_key is None:
            return
        state = item.stash.get(self.state_key, None)
        if state is None:
            self.problems.append(f"缺少 fixture 状态: {report.nodeid}")
            return
        case = item.originalname
        record: dict[str, Any] = {
            "nodeid": report.nodeid,
            "phase": report.when,
            "outcome": report.outcome,
            "test_name": state.test_name,
        }

        if report.failed:
            expected = EXPECTED_FAILURES.get(case)
            if not expected or report.when != expected[0] or (
                expected[1] not in report.longreprtext
            ):
                self.problems.append(f"非预期失败: {report.nodeid}")
            self.failures[case] = report.when
            live = state.page is not None and not state.page.is_closed()
            record["page_alive_at_capture"] = live
            if not live:
                self.problems.append(f"取证时页面已关闭: {report.nodeid}")
            paths = self.evidence(state.test_name)
            record["evidence_before_teardown"] = {
                kind: [str(p.relative_to(PROJECT_ROOT)) for p in files]
                for kind, files in paths.items()
            }
            expected_kinds = {"html", "trace"}
            if case != "test_png_failure":
                expected_kinds.add("png")
            for kind, files in paths.items():
                if kind in expected_kinds and len(files) != 1:
                    self.problems.append(f"缺少或重复 {kind}: {case}")
                if kind not in expected_kinds and files:
                    self.problems.append(f"意外生成 {kind}: {case}")
                for path in files:
                    try:
                        if path.stat().st_size == 0:
                            raise ValueError("空文件")
                        if kind == "png" and not path.read_bytes().startswith(
                            b"\x89PNG\r\n\x1a\n"
                        ):
                            raise ValueError("PNG 签名错误")
                        if kind == "html":
                            html = path.read_text(encoding="utf-8")
                            marker = "welcome" if case == "test_call_failure" else "login-btn"
                            if marker not in html:
                                raise ValueError("未捕获预期页面")
                        if kind == "trace":
                            with ZipFile(path) as archive:
                                if archive.testzip() or not any(
                                    n.endswith(".trace") for n in archive.namelist()
                                ):
                                    raise ValueError("Trace 无效")
                    except Exception as exc:
                        self.problems.append(f"{kind} 文件校验失败: {exc}")

        if report.when == "teardown":
            manager = BrowserManager()
            closed = (
                not manager.is_started and not manager.contexts
                and manager._browser is None and manager._pw is None
                and state.page is not None and state.page.is_closed()
            )
            record["resources_closed"] = closed
            if not closed:
                self.problems.append(f"资源未清理: {report.nodeid}")
            if not state.failed and any(self.evidence(state.test_name).values()):
                self.problems.append(f"成功用例保留了取证文件: {report.nodeid}")
        self.records.append(record)


def main(results_dir: Path | None = None) -> int:
    """复用正式登录用例，同时注入失败；临时测试文件运行后删除。"""
    previous = {key: os.environ.get(key) for key in LOCAL_ACCOUNTS}
    audit = EvidenceAudit()
    try:
        os.environ.update(LOCAL_ACCOUNTS)
        with TemporaryDirectory(
            prefix="_phase54_", dir=PROJECT_ROOT / "tests",
        ) as folder:
            faults = Path(folder) / "test_evidence_faults.py"
            faults.write_text(FAULT_TESTS, encoding="utf-8")
            code = pytest.main([
                str(PROJECT_ROOT / "tests/test_login.py"), str(faults),
                "-c", str(PROJECT_ROOT / "pytest.ini"),
                "--env=test", "--browser=chromium", "--reruns=0",
                "-q", "--tb=short",
                "--alluredir=" + str(results_dir or PROJECT_ROOT / "reports/phase54-allure-results"),
            ], plugins=[LocalSite(), audit])
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    if code != 1 or audit.failures != {
        key: phase for key, (phase, _) in EXPECTED_FAILURES.items()
    }:
        audit.problems.append("内部 pytest 结果不符合故障注入预期")
    passed = sum(
        r["phase"] == "call" and r["outcome"] == "passed"
        for r in audit.records
    )
    teardowns = [r for r in audit.records if r["phase"] == "teardown"]
    if passed != 6 or len(teardowns) != 9:
        audit.problems.append("正常用例或清理阶段数量不符合预期")
    if len({r["test_name"] for r in teardowns}) != 9:
        audit.problems.append("取证目录名称不唯一")
    report_path = PROJECT_ROOT / "reports/phase54-verification.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps({
        "mode": "local simulated login; real fixtures; intentional failures",
        "pytest_exit_code": int(code),
        "verification_passed": not audit.problems,
        "normal_passes": passed,
        "injected_failures": audit.failures,
        "problems": audit.problems,
        "records": audit.records,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Phase 5.4 验证{'通过' if not audit.problems else '失败'}: {report_path}")
    for problem in audit.problems:
        print(f"  - {problem}")
    return 1 if audit.problems else 0


if __name__ == "__main__":
    sys.exit(main())
