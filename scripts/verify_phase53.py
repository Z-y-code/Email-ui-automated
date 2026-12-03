# -*- coding: utf-8 -*-
"""使用浏览器请求拦截模拟登录站点，执行真实登录测试文件。

运行：.venv/bin/python scripts/verify_phase53.py
仅调试框架/POM/测试集成，不代表真实站点登录验收。
"""

import json
import os
from pathlib import Path
import sys
from typing import Callable, Generator
from urllib.parse import urlsplit

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import pytest  # noqa: E402
from playwright.sync_api import Page, Route  # noqa: E402

from core.config_manager import ConfigManager, Settings  # noqa: E402


LOGIN_HTML = """<!doctype html><meta charset="utf-8">
<input data-testid="username"><input data-testid="password" type="password">
<button data-testid="login-btn">登录</button>
<div data-testid="error-message" hidden></div>
<script>
const users = {
  phase53_admin: {password: 'local-admin-password', name: 'Local Admin'},
  phase53_tester: {password: 'local-tester-password', name: 'Local Tester'}
};
document.querySelector('button').onclick = () => {
  const username = document.querySelector('[data-testid="username"]').value;
  const password = document.querySelector('[data-testid="password"]').value;
  setTimeout(() => {
    const user = users[username];
    if (user && user.password === password) {
      localStorage.setItem('display_name', user.name);
      location.href = '/home';
    } else {
      const error = document.querySelector('[data-testid="error-message"]');
      error.textContent = '用户名或密码错误';
      error.hidden = false;
    }
  }, 150);
};
</script>"""

HOME_HTML = """<!doctype html><meta charset="utf-8">
<h1 data-testid="welcome">欢迎登录</h1><span data-testid="user-name"></span>
<script>
const name = localStorage.getItem('display_name');
if (!name) location.replace('/login');
else document.querySelector('[data-testid="user-name"]').textContent = name;
</script>"""

LOCAL_ACCOUNTS = {
    "ACCOUNT_PREFIX_ADMIN_USERNAME": "phase53_admin",
    "ACCOUNT_PREFIX_ADMIN_PASSWORD": "local-admin-password",
    "ACCOUNT_PREFIX_ADMIN_REAL_NAME": "Local Admin",
    "ACCOUNT_PREFIX_TESTER_USERNAME": "phase53_tester",
    "ACCOUNT_PREFIX_TESTER_PASSWORD": "local-tester-password",
    "ACCOUNT_PREFIX_TESTER_REAL_NAME": "Local Tester",
}


def route_local_site(page: Page, settings: Settings) -> Callable[[Route], None]:
    """可由进程内验证器和 xdist worker 插件共同调用。"""
    origin = urlsplit(settings.base_url)

    def respond(route: Route) -> None:
        url = urlsplit(route.request.url)
        if (url.scheme, url.netloc) != (origin.scheme, origin.netloc):
            route.abort()
            return
        html = {"/login": LOGIN_HTML, "/home": HOME_HTML}.get(url.path)
        route.fulfill(
            status=200 if html is not None else 404,
            content_type="text/html; charset=utf-8", body=html or "Not found",
        )

    page.context.route("**/*", respond)
    return respond


class LocalSite:
    """拦截当前 Context 全部请求，调试期间不连接外部站点。"""

    def __init__(self) -> None:
        self.results: list[dict[str, str]] = []

    @pytest.hookimpl(trylast=True)
    def pytest_configure(self, config: pytest.Config) -> None:
        # 本地模拟固定使用默认页面契约，不继承真实站点的本机覆盖。
        ConfigManager.get_settings().raw["pages"] = {}

    @pytest.fixture(autouse=True)
    def local_site(
        self, page: Page, settings: Settings,
    ) -> Generator[None, None, None]:
        respond = route_local_site(page, settings)
        try:
            yield
        finally:
            page.context.unroute("**/*", respond)

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        if report.when == "call" or report.failed:
            self.results.append({
                "nodeid": report.nodeid,
                "phase": report.when,
                "outcome": report.outcome,
            })


def main() -> int:
    """注入本地假账号，运行后恢复当前进程的环境变量。"""
    overrides = LOCAL_ACCOUNTS
    previous = {key: os.environ.get(key) for key in overrides}
    plugin = LocalSite()
    try:
        os.environ.update(overrides)
        code = pytest.main([
            str(PROJECT_ROOT / "tests/test_login.py"),
            "-c", str(PROJECT_ROOT / "pytest.ini"),
            "--env=test", "--browser=chromium", "--reruns=0", "-q",
            "--alluredir=" + str(PROJECT_ROOT / "reports/phase53-allure-results"),
        ], plugins=[plugin])
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    report_path = PROJECT_ROOT / "reports/phase53-verification.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps({
        "mode": "local route simulation; no real-site acceptance",
        "exit_code": int(code),
        "results": plugin.results,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    return int(code)


if __name__ == "__main__":
    sys.exit(main())
