# -*- coding: utf-8 -*-
"""页面元素定位器集中管理（data-testid 优先策略）。

设计要点:
- data-testid 简写: ``^username`` → ``[data-testid="username"]``（由 BasePage._locator 解析）
- 按页面分组、集中维护，避免定位器散落在页面类/测试代码中
- 接入真实业务系统时，只需修改本文件对应常量，页面业务与测试代码无需改动

⚠️ 当前定位器命名基于通用约定，接入真实系统时请按实际 data-testid 对齐。
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class LoginLocators:
    """登录页定位器。"""

    USERNAME_INPUT: str = "^username"
    PASSWORD_INPUT: str = "^password"
    LOGIN_BUTTON: str = "^login-btn"
    ERROR_MESSAGE: str = "^error-message"

    # 可选扩展（验证码 / 记住密码等）
    CAPTCHA_INPUT: str = "^captcha"
    REMEMBER_ME: str = "^remember-me"


@dataclass(frozen=True)
class HomeLocators:
    """登录后首页定位器。"""

    WELCOME_TEXT: str = "^welcome"
    USER_NAME: str = "^user-name"
    LOGOUT_BUTTON: str = "^logout-btn"
    AVATAR: str = "^avatar"
    ACCOUNT_LINK: str = ""
