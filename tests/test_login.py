# -*- coding: utf-8 -*-
"""登录回归：业务操作和等待统一通过 POM 完成。"""

from uuid import uuid4

import pytest

from core.account_manager import Account
from core.report_manager import description, step, title
from pages.home_page import HomePage
from pages.login_page import LoginPage


@pytest.mark.smoke
@pytest.mark.p0
@pytest.mark.accounts("admin", "tester")
@title("多角色成功登录")
@description("验证角色登录后首页就绪及当前账号身份。")
def test_login_success(
    login_page: LoginPage,
    home_page: HomePage,
    account: Account,
) -> None:
    """不同角色均可登录，并展示当前账号身份。"""
    with step("打开登录页并提交账号"):
        login_page.open()
        login_page.login(account.username, account.password)

    with step("等待首页并核对账号身份"):
        home_page.wait_until_loaded()
        assert home_page.is_logged_in(), "登录后未展示首页欢迎信息"
        expected_name = account.real_name or account.username
        assert home_page.get_user_name().strip() == expected_name, "首页账号身份不匹配"


@pytest.mark.regression
@pytest.mark.p1
@pytest.mark.accounts("tester")
@title("错误密码拒绝登录")
@description("验证错误提示非空，且错误密码不能获得登录状态。")
def test_login_wrong_password(
    login_page: LoginPage,
    home_page: HomePage,
    account: Account,
) -> None:
    """错误密码应展示错误提示，且不能进入已登录状态。"""
    wrong_password = f"invalid-{uuid4().hex}"
    while wrong_password == account.password:
        wrong_password = f"invalid-{uuid4().hex}"

    with step("使用错误密码提交登录"):
        login_page.open()
        login_page.login(account.username, wrong_password)

    with step("验证拒绝登录并展示错误提示"):
        login_page.wait_for_error()
        assert login_page.is_error_displayed(), "错误密码未展示错误提示"
        assert login_page.get_error_message().strip(), "登录错误提示为空"
        assert not home_page.is_logged_in(), "错误密码不应获得登录状态"


@pytest.mark.regression
@pytest.mark.p1
@pytest.mark.parametrize(
    ("username", "password"),
    [("", "dummy-password"), ("dummy-user", ""), ("", "")],
    ids=["empty-username", "empty-password", "both-empty"],
)
@title("POM 拒绝空凭据")
@description("只验证页面对象输入校验，不代表真实站点表单校验。")
def test_login_rejects_empty_credentials(
    login_page: LoginPage,
    username: str,
    password: str,
) -> None:
    """验证 LoginPage 的输入校验，不代表站点表单校验验收。"""
    with step("检查空凭据被页面对象拒绝"):
        with pytest.raises(ValueError, match="用户名和密码不能为空"):
            login_page.login(username, password)
