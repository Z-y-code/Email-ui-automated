"""报告归档、环境信息及生成错误边界。"""

from dataclasses import replace
from pathlib import Path

import pytest

from core.config_manager import ConfigManager
from core.report_manager import ReportError, ReportManager


def test_archive_preserves_old_files(tmp_path: Path) -> None:
    manager = ReportManager(tmp_path / "results")
    manager.results_dir.mkdir()
    (manager.results_dir / "old-result.json").write_text("{}")
    archived = manager.archive_results()
    assert archived is not None
    assert (archived / "old-result.json").read_text() == "{}"
    assert list(manager.results_dir.iterdir()) == []
    assert manager.archive_results() is None


def test_archive_rejects_project_root() -> None:
    with pytest.raises(ReportError):
        ReportManager(Path.cwd()).archive_results()


def test_environment_escapes_newline_and_unicode(tmp_path: Path) -> None:
    path = ReportManager(tmp_path).write_environment({"Label": "测试\nnext=value"})
    text = path.read_text(encoding="ascii")
    assert text == "Label=\\u6d4b\\u8bd5\\nnext\\=value\n"
    assert not list(tmp_path.glob("*.tmp"))


def test_environment_omits_credentials(config_dir: Path, tmp_path: Path) -> None:
    settings = replace(
        ConfigManager.load("test"),
        base_url="https://user:secret@example.invalid:8443/private?token=hidden",
    )
    path = ReportManager(tmp_path).write_settings(settings, "firefox", False)
    text = path.read_text()
    assert "firefox" in text and "Headless=false" in text
    assert "example.invalid" in text
    for value in ("secret", "user", "private", "token", "hidden"):
        assert value not in text


def test_generate_requires_results(tmp_path: Path) -> None:
    with pytest.raises(ReportError, match="没有 Allure"):
        ReportManager(tmp_path / "absent").generate(tmp_path / "html")


def test_generate_rejects_overlapping_paths(tmp_path: Path) -> None:
    results = tmp_path / "results"
    results.mkdir()
    (results / "one-result.json").write_text("{}")
    with pytest.raises(ReportError, match="相互包含"):
        ReportManager(results).generate(results / "html", clean=True)


def test_generate_reports_missing_cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    results = tmp_path / "results"
    results.mkdir()
    (results / "one-result.json").write_text("{}")
    monkeypatch.setattr("core.report_manager.shutil.which", lambda _: None)
    monkeypatch.setattr("core.report_manager.PROJECT_ROOT", tmp_path / "empty-project")
    with pytest.raises(ReportError, match="未找到 Allure CLI"):
        ReportManager(results).generate(tmp_path / "html")
