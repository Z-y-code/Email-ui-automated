"""账号环境隔离、回退、覆盖与脱敏验证。"""

from pathlib import Path

import pytest

from core.account_manager import Account, AccountError, AccountManager
from utils.yaml_utils import YamlUtils


def test_environment_and_default_fallback(account_data: Path) -> None:
    manager = AccountManager.load("dev")
    assert manager.get_account("tester").username == "dev-user"
    assert manager.get_account("tester", env="test").username == "test-user"
    assert manager.get_account("tester", env="staging").username == "fallback"
    assert manager.get_account("viewer").username == "viewer"


def test_reload_switches_environment(account_data: Path) -> None:
    AccountManager.load("dev")
    manager = AccountManager.load("test")
    assert manager.get_account("tester").username == "test-user"


def test_environment_override(account_data: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ACCOUNT_PREFIX_TESTER_USERNAME", "override-user")
    monkeypatch.setenv("ACCOUNT_PREFIX_TESTER_PASSWORD", "override-pass")
    monkeypatch.setenv("ACCOUNT_PREFIX_TESTER_REAL_NAME", "Override Name")
    account = AccountManager.load("dev").get_account("tester")
    assert (account.username, account.password, account.real_name) == (
        "override-user", "override-pass", "Override Name",
    )


def test_missing_role(account_data: Path) -> None:
    with pytest.raises(AccountError, match="不存在"):
        AccountManager.load("test").get_account("absent")


def test_batch_preserves_order_and_roles(account_data: Path) -> None:
    manager = AccountManager.load("test")
    assert [a.role for a in manager.get_accounts(["viewer", "tester"])] == [
        "viewer", "tester",
    ]
    assert manager.get_all_roles() == ["tester", "viewer"]


def test_local_accounts_override_yaml_but_not_environment(
    account_data: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    YamlUtils.safe_dump({"environments": {"dev": {"tester": {
        "username": "local@example.invalid", "password": "local-test-password",
    }}}}, account_data / "accounts.local.yaml")
    manager = AccountManager.load("dev")
    assert manager.get_account("tester").username == "local@example.invalid"
    assert manager.get_account("viewer").username == "viewer"
    monkeypatch.setenv("ACCOUNT_PREFIX_TESTER_USERNAME", "env@example.invalid")
    monkeypatch.setenv("ACCOUNT_PREFIX_TESTER_PASSWORD", "env-test-password")
    assert manager.get_account("tester").username == "env@example.invalid"


@pytest.mark.parametrize("password,masked", [
    ("", ""), ("x", "*"), ("abcd", "****"), ("abcdef", "ab**ef"),
])
def test_password_masking(password: str, masked: str) -> None:
    account = Account("tester", "unit-user", password)
    assert account.masked_password == masked
    assert f"password={masked!r}" in repr(account)
    if password:
        assert f"password={password!r}" not in repr(account)
