# -*- coding: utf-8 -*-
"""测试 fixture：账号、浏览器、页面对象和失败取证。"""
from dataclasses import dataclass
from hashlib import sha256
from typing import Any, Generator,Optional
from uuid import uuid4

import pytest
from playwright.sync_api import Page

from core.account_manager import Account, AccountManager
from core.browser_manager import BrowserManager
from core.config_manager import Settings
from core.logger import get_logger
from core.screenshot_manager import ScreenshotManager
from core.report_manager import ReportManager
from pages.home_page import HomePage
from pages.login_page import LoginPage

logger = get_logger()

@dataclass
class TestState:
    """保存单次测试执行状态，每次重试都会重新创建一个新的 TestState 实例。"""
    test_name:str
    page:Optional[Page] = None
    failed:bool = False

TEST_STATE_KEY = pytest.StashKey[TestState]()


def _build_test_name(request:pytest.FixtureRequest) -> str:
    """生成长度可控、区分 worker和重试的取证名称"""
    worker_input = getattr(request.config,"workerinput",{})
    worker_id = worker_input.get("workerid","main")

    node_hash = sha256(request.node.nodeid.encode("utf-8")).hexdigest()[:12]
    execution_id = uuid4().hex

    return f"{worker_id}_{node_hash}_{execution_id}"
def _capture_failure(state:TestState, phase:str) -> None:
    """分别尝试三类取证，单项失败不阻断其余取证流程"""
    page = state.page
    if page is None:
        return

    evidence = ScreenshotManager(page,
                                 context = page.context,
                                 test_name = state.test_name)
    reason =f"{phase}_failure"
    captures = (
        ("png",evidence.capture_png),("html",evidence.capture_html),("trace",evidence.capture_trace)

    )
    for kind ,capture in captures:
        try:
            path = capture(reason=reason)
            if path is not None:
                ReportManager.attach_file(path, kind, f"{phase} {kind} 证据")
            if path is None:
                logger.warning(
                    f"失败取证未生成文件: kind={kind}, "
                    f"test_name={state.test_name}"
                )
        except Exception as exc:
            logger.warning(
                f"失败取证异常: kind={kind}, "
                f"test_name={state.test_name}, error={exc}"
            )



@pytest.fixture(scope="function")
def browser_manager(request:pytest.FixtureRequest,
                    settings:Settings,
                    browser_name:str,
                    headless_override:Optional[bool],
                    ) -> Generator[BrowserManager, None, None]:
    """每个用例启动独立浏览器，并统一完成Trace 与 资源清理"""
    state = TestState(test_name=_build_test_name(request))
    request.node.stash[TEST_STATE_KEY] = state

    logger.info(f"开始 UI 测试：nodeid={request.node.nodeid},"f"test_name={state.test_name}")
    manager = BrowserManager.start(
        settings=settings,
        browser=browser_name,
        headless=headless_override
    )

    try:
        yield manager
    finally:
        try:
            # 失败时由报告钩子保存 Trace；
            # 保存失败时，close() 仍会尝试兜底保存。
            if not state.failed and state.page is not None:
                manager.discard_trace(state.page.context)
        finally:
            manager.close()
            logger.info(f"UI 测试浏览器已清理："f"test_name={state.test_name}")


@pytest.fixture(scope="function")
def page(
    request:pytest.FixtureRequest,
    browser_manager:BrowserManager,
)->Page:
    """创建当前用例的独立 Context 与 Page"""
    state = request.node.stash[TEST_STATE_KEY]
    current_page = browser_manager.new_page(
        test_name=state.test_name
    )
    state.page = current_page
    return current_page


@pytest.fixture(scope="function")
def account(settings:Settings)->Account:
    """默认使用 tester：accounts 标记的参数化会覆盖此 fixture"""
    manager = AccountManager.load(env=settings.env)
    return manager.get_account("tester",env=settings.env)

@pytest.fixture(scope="function")
def login_page(page:Page)->LoginPage:
    """返回登录页对象，不自动导航或登陆"""
    return LoginPage(page)

@pytest.fixture(scope="function")
def home_page(page:Page)->HomePage:
    """返回首页对象，与login_page 公用当前用例的Page"""
    return HomePage(page)


@pytest.hookimpl(hookwrapper=True, tryfirst=True)
def pytest_runtest_makereport(
    item:pytest.Item,
    call:pytest.CallInfo[Any]
)-> Generator[Any, Any, None]:
    """在 setup/call 失败后、fixture 清理前自动取证"""
    outcome = yield
    report:pytest.TestReport = outcome.get_result()
    if report.failed:
        ReportManager.attach_error(report.longreprtext, report.when)
    state= item.stash.get(TEST_STATE_KEY,None)
    if state is None or not report.failed:
        return

    state.failed = True

    if report.when not in ("setup","call"):
        logger.warning(f"测试清理阶段失败，页面可能已关闭：" f"nodeid={item.nodeid},test_name={state.test_name},phase={report.when}")

        return

    if state.page is None:
        logger.warning(
            f"测试失败时页面尚未创建，无法进行页面取证: "
            f"nodeid={item.nodeid}"
        )
        return

    logger.error(
        f"测试失败，开始取证: nodeid={item.nodeid}, "
        f"phase={report.when}, test_name={state.test_name}"
    )

    try:
        _capture_failure(state,phase=report.when)
    except Exception as exc:
        # 取证异常不能覆盖用例本身的失败结果。
        logger.warning(
            f"失败取证初始化异常: "
            f"test_name={state.test_name}, error={exc}"
        )
    
