"""可在 xdist worker 中加载的本地页面模拟 fixture。"""

from typing import Generator

import pytest
from playwright.sync_api import Page

from core.config_manager import ConfigManager, Settings
from scripts.verify_phase53 import route_local_site


@pytest.hookimpl(trylast=True)
def pytest_configure(config: pytest.Config) -> None:
    ConfigManager.get_settings().raw["pages"] = {}


@pytest.fixture(autouse=True)
def local_site(page: Page, settings: Settings) -> Generator[None, None, None]:
    handler = route_local_site(page, settings)
    try:
        yield
    finally:
        page.context.unroute("**/*", handler)
