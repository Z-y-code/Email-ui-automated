"""配置优先级、缺省值及单例生命周期验证。"""

from pathlib import Path

import pytest

from core.config_manager import ConfigError, ConfigManager, SUPPORTED_ENVS
from utils.yaml_utils import YamlUtils


@pytest.mark.parametrize("env", SUPPORTED_ENVS)
def test_all_environments(config_dir: Path, env: str) -> None:
    settings = ConfigManager.load(env)
    assert settings.env == env
    assert settings.base_url == f"https://{env}.invalid"
    assert settings.timeout.global_timeout == 12
    assert settings.timeout.navigation == 30
    assert settings.browser.type == "chromium"
    assert ConfigManager.get_settings() is settings


def test_environment_priority(config_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert ConfigManager.load().env == "dev"
    monkeypatch.setenv("UI_TEST_ENV", "test")
    assert ConfigManager.load().env == "test"
    assert ConfigManager.load(" staging ").env == "staging"


def test_invalid_environment(config_dir: Path) -> None:
    with pytest.raises(ConfigError, match="不支持的环境"):
        ConfigManager.load("unknown")


def test_settings_require_initialization() -> None:
    with pytest.raises(ConfigError, match="配置尚未加载"):
        ConfigManager.get_settings()


def test_reset_requires_reload(config_dir: Path) -> None:
    ConfigManager.load("test")
    ConfigManager.reset()
    with pytest.raises(ConfigError):
        ConfigManager.get_settings()
    assert ConfigManager.load("dev").env == "dev"


def test_secret_overrides(config_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UI_TEST_WEBHOOK_URL", "https://notify.invalid/hook")
    monkeypatch.setenv("UI_TEST_AUTH_USERNAME", "local-user")
    monkeypatch.setenv("UI_TEST_AUTH_PASSWORD", "local-password")
    settings = ConfigManager.load("test")
    assert settings.notification.webhook_url == "https://notify.invalid/hook"
    assert settings.auth.username == "local-user"
    assert settings.auth.password == "local-password"


def test_base_url_environment_override(config_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UI_TEST_BASE_URL", "https://override.invalid")
    assert ConfigManager.load("test").base_url == "https://override.invalid"


def test_optional_notification_defaults(config_dir: Path) -> None:
    YamlUtils.safe_dump({"base_url": "https://minimal.invalid"}, config_dir / "dev.yaml")
    settings = ConfigManager.load("dev")
    assert not settings.notification.enabled
    assert settings.notification.webhook_url == ""


def test_missing_config_file(config_dir: Path) -> None:
    (config_dir / "prod.yaml").unlink()
    with pytest.raises(FileNotFoundError):
        ConfigManager.load("prod")
