"""YAML、路径、时间和日志的独立行为验证。"""

from datetime import datetime
from pathlib import Path
import subprocess
import sys

import pytest

from utils import path_utils, time_utils
from utils.yaml_utils import YamlUtils


def test_yaml_roundtrip(tmp_path: Path) -> None:
    target = tmp_path / "nested/config.yaml"
    data = {"name": "测试", "nested": {"enabled": True}, "items": [1, 2]}
    YamlUtils.safe_dump(data, target)
    assert YamlUtils.safe_load(target) == data


@pytest.mark.parametrize("content", ["- list\n", "key: [unterminated"])
def test_yaml_rejects_invalid_input(tmp_path: Path, content: str) -> None:
    target = tmp_path / "invalid.yaml"
    target.write_text(content)
    with pytest.raises(ValueError):
        YamlUtils.safe_load(target)


def test_empty_and_missing_yaml(tmp_path: Path) -> None:
    target = tmp_path / "empty.yaml"
    target.touch()
    assert YamlUtils.safe_load(target) == {}
    with pytest.raises(FileNotFoundError):
        YamlUtils.safe_load(tmp_path / "missing.yaml")


def test_deep_merge_preserves_inputs() -> None:
    base = {"nested": {"keep": 1, "replace": 2}, "items": [1]}
    override = {"nested": {"replace": 3}, "items": [2]}
    assert YamlUtils.deep_merge(base, override) == {
        "nested": {"keep": 1, "replace": 3}, "items": [2],
    }
    assert base == {"nested": {"keep": 1, "replace": 2}, "items": [1]}
    assert override == {"nested": {"replace": 3}, "items": [2]}


def test_environment_placeholders(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UNIT_DEFINED", "resolved")
    monkeypatch.delenv("UNIT_UNDEFINED", raising=False)
    source = {"nested": {"value": "${UNIT_DEFINED}"}, "missing": "${UNIT_UNDEFINED}"}
    assert YamlUtils.resolve_env_placeholders(source) == {
        "nested": {"value": "resolved"}, "missing": "${UNIT_UNDEFINED}",
    }
    assert source["nested"]["value"] == "${UNIT_DEFINED}"


def test_directory_creation_is_idempotent(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    nested = tmp_path / "a/b"
    assert path_utils.ensure_dir(nested) == nested
    assert path_utils.ensure_dir(nested).is_dir()
    monkeypatch.setattr(path_utils, "REPORTS_DIR", tmp_path / "reports")
    results, report = path_utils.get_report_dirs()
    assert results.is_dir() and report.is_dir()


def test_time_formats(monkeypatch: pytest.MonkeyPatch) -> None:
    class FrozenDatetime(datetime):
        @classmethod
        def now(cls) -> datetime:
            return cls(2026, 11, 24, 13, 14, 15)

    monkeypatch.setattr(time_utils, "datetime", FrozenDatetime)
    assert time_utils.get_now_str() == "20261124_131415"
    assert time_utils.get_datetime_str() == "2026-11-24 13:14:15"
    assert time_utils.get_today_str() == "20261124"
    assert time_utils.get_now_str("%H:%M") == "13:14"


def test_logger_writes_and_reinitializes(tmp_path: Path) -> None:
    # 子进程隔离全局 loguru handlers，避免破坏 pytest 会话日志。
    result = subprocess.run([
        sys.executable, "-c",
        "from core.logger import setup_logger, get_logger; "
        "import sys; "
        "setup_logger(sys.argv[1]); setup_logger(sys.argv[1]); "
        "get_logger().debug('UNIT_LOG_MARKER'); "
        "get_logger().complete(); get_logger().remove()",
        str(tmp_path),
    ], cwd=path_utils.PROJECT_ROOT, capture_output=True, text=True, timeout=20)
    assert result.returncode == 0, result.stderr
    logs = list(tmp_path.glob("test_*.log"))
    assert len(logs) == 1
    assert logs[0].read_text().count("UNIT_LOG_MARKER") == 1
