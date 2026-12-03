"""纯 Python 单元测试隔离，不请求 page 或 browser_manager。"""

import os
from pathlib import Path

import pytest

from core import account_manager, config_manager
from utils.yaml_utils import YamlUtils


@pytest.fixture(autouse=True)
def isolated_managers(monkeypatch: pytest.MonkeyPatch) -> None:
    """隔离单例与环境变量，结束后恢复 pytest 会话原状态。"""
    monkeypatch.setattr(config_manager.ConfigManager, "_instance", None)
    monkeypatch.setattr(account_manager.AccountManager, "_instance", None)
    for key in list(os.environ):
        if key.startswith(("UI_TEST_", "ACCOUNT_PREFIX_")):
            monkeypatch.delenv(key)


@pytest.fixture
def config_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    folder = tmp_path / "config"
    for env in config_manager.SUPPORTED_ENVS:
        YamlUtils.safe_dump({
            "base_url": f"https://{env}.invalid",
            "notification": {},
            "timeout": {"global": 12},
        }, folder / f"{env}.yaml")
    monkeypatch.setattr(config_manager, "CONFIG_DIR", folder)
    return folder


@pytest.fixture
def account_data(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    YamlUtils.safe_dump({
        "default": {
            "tester": {"username": "fallback", "password": "fallback-pass"},
            "viewer": {"username": "viewer", "password": "viewer-pass"},
        },
        "environments": {
            "dev": {"tester": {"username": "dev-user", "password": "dev-pass"}},
            "test": {"tester": {"username": "test-user", "password": "test-pass"}},
        },
    }, tmp_path / "accounts.yaml")
    monkeypatch.setattr(account_manager, "DATA_DIR", tmp_path)
    return tmp_path
