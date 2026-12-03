"""本机页面配置优先级和 POM 定位器接入验证，不启动浏览器。"""

from pathlib import Path
from typing import cast
from unittest.mock import Mock

from playwright.sync_api import Page
import pytest

from core.config_manager import ConfigManager
from pages.home_page import HomePage
from pages.login_page import LoginPage
from pages.profile import load_profile
from utils.yaml_utils import YamlUtils


def test_profile_defaults_without_loaded_settings() -> None:
    profile = load_profile("login", "/login")
    assert profile.path == "/login" and profile.selectors == {}


def test_local_profile_changes_actual_pom_operations(
    config_dir: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    YamlUtils.safe_dump({"pages": {"login": {
        "path": "/account/login", "selectors": {"USERNAME_INPUT": 'input[name="email"]'},
    }, "home": {"path": "/account"}}}, config_dir / "dev.local.yaml")
    ConfigManager.load("dev")
    login = LoginPage(cast(Page, object()))
    home = HomePage(cast(Page, object()))
    calls = []
    monkeypatch.setattr(login, "fill", lambda selector, value: calls.append((selector, value)))
    login.input_username("unit@example.invalid")
    assert calls == [('input[name="email"]', 'unit@example.invalid')]
    assert login.URL_PATH == "/account/login" and home.URL_PATH == "/account"


def test_environment_base_url_wins_over_local_yaml(config_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    YamlUtils.safe_dump({"base_url": "https://local.invalid"}, config_dir / "dev.local.yaml")
    assert ConfigManager.load("dev").base_url == "https://local.invalid"
    monkeypatch.setenv("UI_TEST_BASE_URL", "https://environment.invalid")
    assert ConfigManager.load("dev").base_url == "https://environment.invalid"


@pytest.mark.parametrize("account_destination", ["/account", "/account/login"])
def test_authenticated_account_handles_password_gate_after_login(
    config_dir: Path, monkeypatch: pytest.MonkeyPatch, account_destination: str,
) -> None:
    YamlUtils.safe_dump({"pages": {"login": {"path": "/account/login"}, "home": {
        "path": "/account",
        "password_gate_path": "/password",
        "selectors": {"ACCOUNT_LINK": 'a[href="/account"]'},
    }}}, config_dir / "dev.local.yaml")
    ConfigManager.load("dev")
    page = Mock(url="https://local.invalid/password")
    home = HomePage(cast(Page, page))

    def unlock() -> bool:
        page.url = "https://local.invalid/"
        return True

    def click(locator: object) -> None:
        assert locator is page.locator.return_value.first
        page.url = f"https://local.invalid{account_destination}"

    def wait_for_url(predicate, **kwargs) -> None:
        assert predicate(page.url)

    page.wait_for_url.side_effect = wait_for_url

    unlock_gate = Mock(side_effect=unlock)
    monkeypatch.setattr(home, "unlock_password_gate", unlock_gate)
    monkeypatch.setattr(home, "click", click)
    wait_visible = Mock()
    monkeypatch.setattr(home, "wait_visible", wait_visible)

    if account_destination == "/account/login":
        with pytest.raises(RuntimeError, match="被重定向至登录页 /account/login"):
            home.wait_until_authenticated()
    else:
        assert home.wait_until_authenticated() is home
        assert [call.args[0] for call in wait_visible.call_args_list] == [
            "#pw-input", "^welcome", "^logout-btn",
        ]
    unlock_gate.assert_called_once_with()


@pytest.mark.parametrize("value", ["//external.invalid/login", "https://external.invalid/login", ""])
def test_profile_rejects_nonlocal_path(config_dir: Path, value: str) -> None:
    YamlUtils.safe_dump({"pages": {"login": {"path": value}}}, config_dir / "dev.local.yaml")
    ConfigManager.load("dev")
    with pytest.raises(ValueError, match="站内绝对路径"):
        load_profile("login", "/login")
