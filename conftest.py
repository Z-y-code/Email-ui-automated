#-*- coding: utf-8 -*-
"""pytest 全局入口：命令行参数、配置初始化和账号参数化"""
from typing import Optional
import pytest

from core.account_manager import AccountManager
from core.config_manager import ConfigManager, Settings, SUPPORTED_ENVS
from core.logger import setup_logger
from core.report_manager import ReportManager
from notification.pytest_plugin import NotificationPlugin
from utils.path_utils import LOGS_DIR


SETTINGS_KEY = pytest.StashKey[Settings]()

def pytest_addoption(parser: pytest.Parser)->None:
    """注册平台命令参数"""
    group = parser.getgroup("ui-platform","UI 自动化平台")

    group.addoption(
        "--env",
        action="store",
        default=None,
        choices=SUPPORTED_ENVS,
        help="运行环境，未指定时读取 UI_TEST_ENV,最终默认dev"
    )

    group.addoption(
        "--browser",
        action="store",
        default=None,
        choices=("chromium", "firefox", "webkit"),
        help="浏览器引擎，未指定时使用环境配置"
    )

    group.addoption(
        "--headed",
        action="store_true",
        default=False,
        help="使用有头模式，未指定时使用环境配置"
    )

    group.addoption(
        "--clean-results", action="store_true", default=False,
        help="归档旧 Allure 结果后执行（保留历史文件）",
    )
    group.addoption("--notify", action="store_true", default=False, help="启用飞书通知")
    group.addoption("--no-notify", action="store_true", default=False, help="禁用飞书通知")



@pytest.hookimpl(tryfirst=True)
def pytest_configure(config: pytest.Config)->None:
    """在测试收集和参数化之前初始化配置"""
    worker_input = getattr(config,"workerinput",{})
    worker_id = worker_input.get("workerid","main")

    #不同xdist worker 使用不同日志目录，避免争用同一日志文件
    setup_logger(log_dir=LOGS_DIR / worker_id)

    loaded_settings = ConfigManager.load(
        env=config.getoption("--env"),
    )
    config.stash[SETTINGS_KEY] = loaded_settings
    if config.getoption("--notify") and config.getoption("--no-notify"):
        raise pytest.UsageError("--notify 与 --no-notify 不能同时使用")
    config.addinivalue_line("markers", "owner(*ids): 失败负责人飞书 Open ID/User ID")

    results_dir = config.getoption("allure_report_dir", default=None)
    if results_dir and not hasattr(config, "workerinput") and not config.option.collectonly:
        manager = ReportManager(results_dir)
        if config.getoption("--clean-results"):
            manager.archive_results()

    config.pluginmanager.register(NotificationPlugin(config, loaded_settings), "ui-notifications")


def pytest_sessionstart(session: pytest.Session) -> None:
    """Allure 插件清理目录后写入元数据，兼容 --clean-alluredir。"""
    config = session.config
    results_dir = config.getoption("allure_report_dir", default=None)
    if results_dir and not hasattr(config, "workerinput") and not config.option.collectonly:
        loaded_settings = config.stash[SETTINGS_KEY]
        manager = ReportManager(results_dir)
        manager.write_settings(
            loaded_settings,
            browser=config.getoption("--browser") or loaded_settings.browser.type,
            headless=False if config.getoption("--headed") else loaded_settings.browser.headless,
        )

@pytest.fixture(scope="session")
def settings(pytestconfig: pytest.Config)->Settings:
    """返回当前pytest会话的配置"""
    return pytestconfig.stash[SETTINGS_KEY]

@pytest.fixture(scope="session")
def browser_name(
    pytestconfig: pytest.Config,
    settings: Settings
)->str:
    """浏览器引擎：命令行优先于yaml配置"""
    return pytestconfig.getoption("--browser") or settings.browser.type


@pytest.fixture(scope="session")
def headless_override(
    pytestconfig: pytest.Config,
)->Optional[bool]:
    """--headed 时返回False，否则交由 BrowserManager 使用配置"""
    if pytestconfig.getoption("--headed"):
        return False
    return None

def pytest_generate_tests(metafunc: pytest.Metafunc)->None:
    """根据 accounts 标记生成多账号测试实例"""
    marker = metafunc.definition.get_closest_marker("accounts")
    if marker is None:
        return

    if "account" not in metafunc.fixturenames:
        raise pytest.UsageError(f"{metafunc.definition.nodeid}: "
            "使用 accounts 标记时，测试或其 fixture 必须依赖 account。")

    roles = list(marker.args)
    if(marker.kwargs or not roles or any(
        not isinstance(role, str) or not role.strip() for role in roles
    )):
        raise pytest.UsageError(f"{metafunc.definition.nodeid}: "
            '请使用 @pytest.mark.accounts("admin", "tester")，'
            "角色名必须是非空字符串，且不接受关键字参数。")

    loaded_settings = metafunc.config.stash[SETTINGS_KEY]
    manager = AccountManager.load(env=loaded_settings.env)
    accounts = manager.get_accounts(roles,env=loaded_settings.env)

    metafunc.parametrize("account", accounts, ids=roles)

