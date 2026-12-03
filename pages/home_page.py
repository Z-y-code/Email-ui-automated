# -*- coding: utf-8 -*-
"""HomePage：登录后首页页面对象（POM）。

原则：仅描述业务，不直接操作元素（所有元素操作由 BasePage 统一封装）。
"""
from typing import Optional
from urllib.parse import urlsplit

from playwright.sync_api import Page

from core.base_page import BasePage
from pages.locators import HomeLocators
from pages.profile import load_profile


class HomePage(BasePage):
    """登录后首页。

    用法::

        from pages.home_page import HomePage

        home = HomePage(page)
        assert home.is_logged_in()
        home.logout()
    """

    URL_PATH = "/home"

    def __init__(self, page: Page, base_url: Optional[str] = None) -> None:
        """初始化首页对象。

        Args:
            page: Playwright Page 对象。
            base_url: 站点根地址（可选，默认取配置 base_url）。
        """
        super().__init__(page, base_url)
        profile = load_profile("home", self.URL_PATH)
        self.URL_PATH = profile.path
        self._loc = HomeLocators(**profile.selectors)
        self._password_gate_path = profile.password_gate_path
        self._account_identity_configured = "USER_NAME" in profile.selectors

    # ============= 导航 =============

    def open(self) -> "HomePage":
        """打开首页。"""
        self.open_url(self.URL_PATH)
        return self

    # ============= 业务操作 =============

    def logout(self) -> None:
        """点击登出按钮。"""
        self.click(self._loc.LOGOUT_BUTTON)

    # ============= 业务断言 =============

    def wait_until_loaded(self) -> "HomePage":
        """等待登录跳转完成及首页关键内容可见。"""
        self.wait_until_authenticated()
        if self._loc.ACCOUNT_LINK and not self._account_identity_configured:
            raise ValueError("已进入账号页，但缺少 pages.home.selectors.USER_NAME 身份定位器")
        self.wait_visible(self._loc.USER_NAME)
        return self

    def wait_until_authenticated(self) -> "HomePage":
        """等待登录后的页面标识。"""
        self._follow_account_entry()
        self.wait_visible(self._loc.WELCOME_TEXT)
        if self._loc.ACCOUNT_LINK:
            self.wait_visible(self._loc.LOGOUT_BUTTON)
        return self

    def _follow_account_entry(self) -> None:
        """处理登录后密码门，再使用站点提供的账号入口。"""
        if not self._loc.ACCOUNT_LINK:
            return
        landing_paths = {"/", self.URL_PATH, self._password_gate_path}
        self._page.wait_for_url(lambda url: urlsplit(url).path in landing_paths, wait_until="load")
        if urlsplit(self._page.url).path == self._password_gate_path:
            self.wait_visible(self.PASSWORD_GATE_INPUT)
            self.unlock_password_gate()
            self._page.wait_for_url(
                lambda url: urlsplit(url).path in {"/", self.URL_PATH}, wait_until="load"
            )
        if urlsplit(self._page.url).path != self.URL_PATH:
            login_path = load_profile("login", "/login").path
            self.click(self._locator(self._loc.ACCOUNT_LINK).first)
            self._page.wait_for_url(
                lambda url: urlsplit(url).path in {self.URL_PATH, login_path},
                wait_until="commit",
            )
            if urlsplit(self._page.url).path == login_path:
                raise RuntimeError(f"访问账号页 {self.URL_PATH} 后被重定向至登录页 {login_path}")

    def get_welcome_text(self) -> str:
        """获取欢迎信息文案。"""
        return self.get_text(self._loc.WELCOME_TEXT)

    def get_user_name(self) -> str:
        """获取当前登录用户名。"""
        return self.get_text(self._loc.USER_NAME)

    def is_logged_in(self) -> bool:
        """判断是否已登录（欢迎信息可见）。"""
        return self.is_visible(self._loc.WELCOME_TEXT)
