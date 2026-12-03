"""执行编排的退出码、结果回退及命令隔离验证。"""

import json
from pathlib import Path

import pytest

from scripts.run_tests import command, exit_code, load_summary, parser


@pytest.mark.parametrize("pytest_code,report_failed,expected", [
    (0, False, 0), (0, True, 1), (1, True, 1), (2, True, 2),
    (4, True, 4), (5, False, 5), (-15, False, 143),
])
def test_exit_status_priority(pytest_code: int, report_failed: bool, expected: int) -> None:
    assert exit_code(pytest_code, report_failed) == expected


def test_command_isolates_artifacts_and_suppresses_child_notice(tmp_path: Path) -> None:
    args = parser().parse_args(["--mode", "local", "--workers", "2", "--notify"])
    invocation = command(args, tmp_path, "test", "chromium")
    assert "--no-notify" in invocation and "--notify" not in invocation
    assert "--alluredir=" + str(tmp_path / "allure-results") in invocation
    assert "--junitxml=" + str(tmp_path / "junit.xml") in invocation
    assert "--reruns=0" in invocation
    assert "tests/test_login.py" in invocation
    assert invocation[-2:] == ["-n", "2"]


def test_corrupt_allure_falls_back_to_execution_summary(tmp_path: Path) -> None:
    (tmp_path / "bad-result.json").write_text("invalid")
    (tmp_path / "execution-summary.json").write_text(json.dumps({
        "tests": [{"name": "case", "status": "failed", "owners": ["ou_owner"]}],
        "duration_seconds": 1.5,
    }))
    summary, source = load_summary(tmp_path, 1)
    assert source == "pytest_fallback"
    assert summary.exit_code == 1 and summary.count("failed") == 1
    assert summary.failures[0].owners == ("ou_owner",)


def test_missing_results_preserves_configuration_error(tmp_path: Path) -> None:
    summary, _ = load_summary(tmp_path, 4)
    assert summary.total == 0 and summary.has_failure


def test_notice_flags_are_exclusive() -> None:
    with pytest.raises(SystemExit) as error:
        parser().parse_args(["--notify", "--no-notify"])
    assert error.value.code == 2
