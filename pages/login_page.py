# -*- coding: utf-8 -*-
"""LoginPage：登录页页面对象（POM）。

原则：仅描述业务，不直接操作元素（所有元素操作由 BasePage 统一封装）。
"""
from typing import Optional

from playwright.sync_api import Page

from core.base_page import BasePage
from pages.locators import LoginLocators
from pages.profile import load_profile


class LoginPage(BasePage):
    """登录页。

    用法::

        from pages.login_page import LoginPage

        login_page = LoginPage(page)
        login_page.open()
        login_page.login("admin", "******")
    """

    URL_PATH = "/login"

    def __init__(self, page: Page, base_url: Optional[str] = None) -> None:
        """初始化登录页对象。

        Args:
            page: Playwright Page 对象。
            base_url: 站点根地址（可选，默认取配置 base_url）。
        """
        super().__init__(page, base_url)
        profile = load_profile("login", self.URL_PATH)
        self.URL_PATH = profile.path
        self._loc = LoginLocators(**profile.selectors)

    # ============= 导航 =============

    def open(self,
             *,
             gate_password:Optional[str]=None
             ,timeout:Optional[int]=None
             ) -> "LoginPage":

        """打开登录页，处理密码门并等待登录表单可见"""
        self.goto(self.URL_PATH,
                  password=gate_password,
                  timeout=timeout)

        self.wait_visible(self._loc.USERNAME_INPUT)
        self.wait_visible(self._loc.PASSWORD_INPUT)
        self.wait_visible(self._loc.LOGIN_BUTTON)

        return self

    # ============= 基础业务操作 =============

    def input_username(self, username: str) -> "LoginPage":
        """输入用户名（支持链式调用）。"""
        self.fill(self._loc.USERNAME_INPUT, username)
        return self

    def input_password(self, password: str) -> "LoginPage":
        """输入密码（支持链式调用）。"""
        self.fill(self._loc.PASSWORD_INPUT, password)
        return self

    def click_login(self) -> None:
        """点击登录按钮。"""
        self.click(self._loc.LOGIN_BUTTON)

    def login(self, username: str, password: str) -> None:
        """组合登录：输入账号密码并提交。

        Args:
            username: 用户名。
            password: 密码。

        Raises:
            ValueError: 用户名或密码为空。
        """
        if not username or not password:
            raise ValueError("用户名和密码不能为空")
        self.input_username(username)
        self.input_password(password)
        self.click_login()

    # ============= 业务断言 =============

    def wait_for_error(self) -> "LoginPage":
        """等待异步登录错误提示出现。"""
        self.wait_visible(self._loc.ERROR_MESSAGE)
        return self

    def get_error_message(self) -> str:
        """获取登录错误提示文案；无错误提示时返回空串。"""
        try:
            return self.get_text(self._loc.ERROR_MESSAGE)
        except Exception:
            return ""

    def is_error_displayed(self) -> bool:
        """登录错误提示是否可见。"""
        return self.is_visible(self._loc.ERROR_MESSAGE)
