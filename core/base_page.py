# -*- coding: utf-8 -*-
"""BasePage：页面基础操作封装（POM 页面对象基类）。

设计要点:
- 定位策略: data-testid 优先，其次 CSS / text / placeholder
- 显式等待: 所有操作前自动等待可见/可点击
- 操作日志: 每个操作记录日志
- 类型注解: 全量类型标注，便于 IDE 提示
"""
from pathlib import Path
from typing import Any, List, Optional, Union

from playwright.sync_api import (
    Download,
    Locator,
    Page,
    TimeoutError as PlaywrightTimeoutError,
)

from .config_manager import ConfigManager
from .logger import get_logger

logger = get_logger()

# 定位器策略: 优先 data-testid
LocatorType = Union[str, Locator]


class BasePage:
    """页面对象基类。

    用法::

        class LoginPage(BasePage):
            def __init__(self, page: Page):
                super().__init__(page)
                self.username_input = '^username'

            def input_username(self, username: str) -> None:
                self.fill(self.username_input, username)
    """

    # 密码门定位器（通用站点密码保护，如 /password 密码页）
    PASSWORD_GATE_INPUT: str = "#pw-input"
    PASSWORD_GATE_SUBMIT: str = "#pw-btn"

    def __init__(self, page: Page, base_url: Optional[str] = None) -> None:
        """初始化页面对象。

        Args:
            page: Playwright Page 对象。
            base_url: 站点根地址（可选，默认取配置）。
        """
        self._page = page
        self._base_url = base_url or self._get_config_base_url()

    # ============= 页面导航 =============

    def open_url(self, url: str, timeout: Optional[int] = None) -> None:
        """打开指定 URL（相对路径自动拼接 base_url）。"""
        full_url = url
        if not url.startswith(("http://", "https://", "file://", "about:")):
            full_url = f"{self._base_url.rstrip('/')}/{url.lstrip('/')}"
        ms = timeout if timeout is not None else self._get_navigation_timeout()
        logger.info(f"打开页面: {full_url}")
        self._page.goto(full_url, timeout=ms, wait_until="load")

    def goto(
        self,
        url: str,
        *,
        password: Optional[str] = None,
        timeout: Optional[int] = None,
    ) -> "BasePage":
        """访问页面并自动处理密码门（若存在）。

        流程：打开 URL → 检测密码输入框 → 输入密码 → 提交 → 等待跳转。

        Args:
            url: 目标 URL（相对路径自动拼接 base_url）。
            password: 密码门密码，默认取配置 auth.password。
            timeout: 导航超时（毫秒）。

        Returns:
            self，支持链式调用。
        """
        self.open_url(url, timeout=timeout)
        self.unlock_password_gate(password)
        return self

    def unlock_password_gate(self, password: Optional[str] = None) -> bool:
        """检测并解锁密码门。

        若当前页面存在密码输入框（如 Vercel 风格 /password 页），
        自动输入密码并提交，然后等待页面跳转。

        Args:
            password: 密码，默认取配置 auth.password。

        Returns:
            True 表示检测到并完成解锁；False 表示无密码门或未配置密码。

        Raises:
            ValueError: 检测到密码门，但没有可用密码。
            PlaywrightTimeoutError: 提交后密码门未在规定时间内消失。

        Note:
            密码门消失不代表业务页面已就绪。
            调用方仍需等待目标页面的标志元素。
        """
        if not self._has_password_gate():
            return False
        pwd = (
            self._get_auth_password()
            if password is None
            else password
        )
        if not pwd:
            raise ValueError("检测到密码门但未配置密码，请设置 UI_TEST_AUTH_PASSWORD 或传入 password 参数")
        logger.info("检测到密码门，开始解锁")
        self.fill(self.PASSWORD_GATE_INPUT, pwd)
        self.click(self.PASSWORD_GATE_SUBMIT)
        timeout_ms = self._get_navigation_timeout()
        try:
            self._locator(self.PASSWORD_GATE_INPUT).wait_for(state="hidden",timeout=timeout_ms)
        except PlaywrightTimeoutError as exc:
            raise TimeoutError(f"密码门提交后仍存在，可能密码错误或页面未跳转 ({timeout_ms}ms)") from exc
        logger.info("密码门已解锁,继续等待目标业务页面")
        return True

    
    def _has_password_gate(self, timeout: int = 2000) -> bool:
        """在指定时间内检测密码门，超时单位为毫秒。

        只将等待超时视为未发现密码门；
        页面关闭、定位器错误等异常继续向上传递。
        """
        if timeout <=0:
            raise ValueError("密码门检测超时必须大于 0ms")
        try:
            self._locator(self.PASSWORD_GATE_INPUT).wait_for(state="visible", timeout=timeout)
        except PlaywrightTimeoutError:
            return False
        return True   

    def _get_auth_password(self) -> str:
        """从配置读取密码门密码。"""
        try:
            return ConfigManager.get_settings().auth.password
        except Exception:
            return ""

    def get_current_url(self) -> str:
        """获取当前页面 URL。"""
        return self._page.url

    def get_title(self) -> str:
        """获取当前页面标题。"""
        return self._page.title()

    # ============= 元素定位 =============

    def _locator(self, selector: LocatorType) -> Locator:
        """将选择器转换为 Locator。

        支持三种入参:
          - Locator 对象
          - data-testid 简写（^ 开头，如 ^username → [data-testid="username"]）
          - 完整 CSS / XPath 表达式
        """
        if isinstance(selector, Locator):
            return selector
        text = selector.strip()
        if text.startswith("^"):
            return self._page.locator(f'[data-testid="{text[1:]}"]')
        if text.startswith(("//", "(//")):
            return self._page.locator(f"xpath={text}")
        return self._page.locator(text)

    def get_element(self, selector: LocatorType) -> Locator:
        """获取元素定位器。"""
        return self._locator(selector)

    # ============= 基础操作 =============

    def click(
        self,
        selector: LocatorType,
        *,
        timeout: Optional[int] = None,
        force: bool = False,
        **kwargs: Any,
    ) -> None:
        """点击元素（自动等待可点击）。"""
        loc = self._locator(selector)
        ms = timeout if timeout is not None else self._get_wait_timeout()
        logger.debug(f"点击元素: {selector}")
        loc.click(timeout=ms, force=force, **kwargs)

    def fill(
        self,
        selector: LocatorType,
        value: str,
        *,
        timeout: Optional[int] = None,
    ) -> None:
        """填充输入框（自动清空）。"""
        loc = self._locator(selector)
        ms = timeout if timeout is not None else self._get_wait_timeout()
        logger.debug(f"填充输入框: {selector} = {_mask_value(selector, value)}")
        loc.fill(value, timeout=ms)

    def input_text(
        self,
        selector: LocatorType,
        value: str,
        *,
        timeout: Optional[int] = None,
    ) -> None:
        """逐字符输入文本（模拟键盘输入）。"""
        loc = self._locator(selector)
        ms = timeout if timeout is not None else self._get_wait_timeout()
        logger.debug(f"输入文本: {selector} = {_mask_value(selector, value)}")
        loc.fill("", timeout=ms)
        loc.press_sequentially(value, timeout=ms)

    def type_text(
        self,
        selector: LocatorType,
        value: str,
        *,
        timeout: Optional[int] = None,
    ) -> None:
        """兼容命名：input_text 的别名。"""
        self.input_text(selector, value, timeout=timeout)

    def get_text(self, selector: LocatorType, *, timeout: Optional[int] = None) -> str:
        """获取元素文本内容（去除首尾空白）。"""
        loc = self._locator(selector)
        ms = timeout if timeout is not None else self._get_wait_timeout()
        text = loc.inner_text(timeout=ms)
        logger.debug(f"获取文本: {selector} = {text[:50]!r}")
        return text.strip()

    def get_attribute(
        self,
        selector: LocatorType,
        name: str,
        *,
        timeout: Optional[int] = None,
    ) -> Optional[str]:
        """获取元素属性（如 href / value / class）。"""
        loc = self._locator(selector)
        ms = timeout if timeout is not None else self._get_wait_timeout()
        value = loc.get_attribute(name, timeout=ms)
        logger.debug(f"获取属性: {selector}.attr({name}) = {value!r}")
        return value

    def get_value(
        self,
        selector: LocatorType,
        *,
        timeout: Optional[int] = None,
    ) -> str:
        """获取输入框当前值（input_value）。"""
        loc = self._locator(selector)
        ms = timeout if timeout is not None else self._get_wait_timeout()
        value = loc.input_value(timeout=ms)
        logger.debug(f"获取输入值: {selector} = {_mask_value(selector, value)!r}")
        return value

    def is_visible(self, selector: LocatorType, *, timeout: Optional[int] = None) -> bool:
        """元素是否可见。"""
        loc = self._locator(selector)
        ms = timeout if timeout is not None else self._get_wait_timeout()
        try:
            return loc.is_visible(timeout=ms)
        except Exception:
            return False

    def is_hidden(self, selector: LocatorType, *, timeout: Optional[int] = None) -> bool:
        """元素是否隐藏/不存在。"""
        loc = self._locator(selector)
        ms = timeout if timeout is not None else self._get_wait_timeout()
        try:
            return loc.is_hidden(timeout=ms)
        except Exception:
            return True

    # ============= 显式等待 =============

    def wait_visible(self, selector: LocatorType, *, timeout: Optional[int] = None) -> None:
        """等待元素可见。

        Raises:
            TimeoutError: 超时仍不可见。
        """
        loc = self._locator(selector)
        ms = timeout if timeout is not None else self._get_wait_timeout()
        logger.debug(f"等待元素可见: {selector}")
        try:
            loc.wait_for(state="visible", timeout=ms)
        except Exception as exc:
            raise TimeoutError(f"等待元素可见超时: {selector} ({ms}ms)") from exc

    def wait_hidden(self, selector: LocatorType, *, timeout: Optional[int] = None) -> None:
        """等待元素隐藏/消失。

        Raises:
            TimeoutError: 超时仍可见。
        """
        loc = self._locator(selector)
        ms = timeout if timeout is not None else self._get_wait_timeout()
        logger.debug(f"等待元素隐藏: {selector}")
        try:
            loc.wait_for(state="hidden", timeout=ms)
        except Exception as exc:
            raise TimeoutError(f"等待元素隐藏超时: {selector} ({ms}ms)") from exc

    def wait_clickable(self, selector: LocatorType, *, timeout: Optional[int] = None) -> None:
        """等待元素可点击（可见 + 启用）。"""
        self.wait_visible(selector, timeout=timeout)
        loc = self._locator(selector)
        ms = timeout if timeout is not None else self._get_wait_timeout()
        try:
            loc.wait_for(state="attached", timeout=ms)
        except Exception as exc:
            raise TimeoutError(f"等待元素可点击超时: {selector} ({ms}ms)") from exc

    def wait_for_text(
        self,
        selector: LocatorType,
        text: str,
        *,
        timeout: Optional[int] = None,
    ) -> None:
        """等待元素包含指定文本。"""
        loc = self._locator(selector)
        ms = timeout if timeout is not None else self._get_wait_timeout()
        logger.debug(f"等待元素包含文本: {selector} = {text!r}")
        try:
            loc.wait_for(state="visible", timeout=ms)
            loc.filter(has_text=text).first.wait_for(state="visible", timeout=ms)
        except Exception as exc:
            raise TimeoutError(f"等待文本超时: {selector} 包含 {text!r} ({ms}ms)") from exc

    def wait_for_page_load(self, *, timeout: Optional[int] = None) -> None:
        """等待页面加载完成。"""
        ms = timeout if timeout is not None else self._get_navigation_timeout()
        logger.debug("等待页面加载完成")
        self._page.wait_for_load_state("load", timeout=ms)


    # ============= 文件操作 =============

    def upload_file(
        self,
        selector: LocatorType,
        files: Union[str, Path, List[Union[str, Path]]],
        *,
        timeout: Optional[int] = None,
    ) -> None:
        """上传文件。"""
        loc = self._locator(selector)
        ms = timeout if timeout is not None else self._get_wait_timeout()
        file_list = files if isinstance(files, list) else [files]
        file_list = [str(f) for f in file_list]
        logger.info(f"上传文件: {file_list}")
        loc.set_input_files(file_list, timeout=ms)

    def download_file(
        self,
        selector: LocatorType,
        save_path: Optional[Union[str, Path]] = None,
        *,
        timeout: Optional[int] = None,
    ) -> Download:
        """下载文件。"""
        loc = self._locator(selector)
        ms = timeout if timeout is not None else self._get_wait_timeout()
        logger.info(f"触发下载: {selector} -> {save_path or '默认目录'}")
        with self._page.expect_download(timeout=ms) as dl_info:
            loc.click(timeout=ms)
        download = dl_info.value
        if save_path:
            download.save_as(str(save_path))
            logger.info(f"文件已保存: {save_path}")
        return download

    # ============= 滚动与选择 =============

    def scroll(self, selector: Optional[LocatorType] = None, *, px: int = 300) -> None:
        """滚动页面或元素。"""
        if selector is None:
            self._page.evaluate(f"window.scrollBy(0, {px})")
        else:
            loc = self._locator(selector)
            loc.scroll_into_view_if_needed()
            loc.evaluate(f"el => el.scrollBy(0, {px})")
        logger.debug(f"滚动: {selector or 'window'} px={px}")

    def scroll_into_view(self, selector: LocatorType) -> None:
        """滚动元素到可视区域。"""
        loc = self._locator(selector)
        loc.scroll_into_view_if_needed()

    def select_option(
        self,
        selector: LocatorType,
        value: Optional[str] = None,
        *,
        label: Optional[str] = None,
        index: Optional[int] = None,
        timeout: Optional[int] = None,
    ) -> None:
        """选择下拉框选项。"""
        loc = self._locator(selector)
        ms = timeout if timeout is not None else self._get_wait_timeout()

        if value is not None:
            loc.select_option(value=value, timeout=ms)
            logger.debug(f"选择下拉: {selector} value={value!r}")
        elif label is not None:
            loc.select_option(label=label, timeout=ms)
            logger.debug(f"选择下拉: {selector} label={label!r}")
        elif index is not None:
            loc.select_option(index=index, timeout=ms)
            logger.debug(f"选择下拉: {selector} index={index}")
        else:
            raise ValueError("select_option 需要提供 value / label / index 之一")

    # ============= 页面/弹窗切换 =============

    def switch_iframe(self, selector: LocatorType) -> Any:
        """切换到 iframe 上下文（返回 frame_locator 供调用方使用）。"""
        logger.debug(f"切换 iframe: {selector}")
        return self._page.frame_locator(str(selector))

    def switch_window(self, index: int = -1) -> Page:
        """切换窗口/标签页。"""
        pages = self._page.context.pages
        target = pages[index]
        target.bring_to_front()
        logger.debug(f"切换窗口: index={index}, url={target.url}")
        return target

    def accept_alert(self) -> None:
        """接受当前对话框（alert/confirm）。"""
        self._page.once("dialog", lambda d: d.accept())

    def dismiss_alert(self) -> None:
        """取消当前对话框（confirm）。"""
        self._page.once("dialog", lambda d: d.dismiss())


    # ============= 截图 =============

    def screenshot(self, path: Optional[Union[str, Path]] = None, **kwargs: Any) -> bytes:
        """页面截图。"""
        full_page = kwargs.pop("full_page", True)
        if path is None:
            return self._page.screenshot(full_page=full_page, **kwargs)
        self._page.screenshot(path=str(path), full_page=full_page, **kwargs)
        logger.info(f"页面截图已保存: {path}")
        return b""

    # ============= 执行 JS =============

    def execute_js(self, script: str, *args: Any) -> Any:
        """执行 JavaScript。"""
        return self._page.evaluate(script, *args)

    # ============= 内部方法 =============

    @staticmethod
    def _get_config_base_url() -> str:
        """从配置读取 base_url。"""
        try:
            return ConfigManager.get_settings().base_url
        except Exception:
            return ""

    def _get_wait_timeout(self) -> int:
        """获取元素等待超时（毫秒）。"""
        try:
            return ConfigManager.get_settings().timeout.element_wait * 1000
        except Exception:
            return 10_000

    def _get_navigation_timeout(self) -> int:
        """获取导航超时（毫秒）。"""
        try:
            return ConfigManager.get_settings().timeout.navigation * 1000
        except Exception:
            return 30_000

    # ============= 页面对象属性 =============

    @property
    def page(self) -> Page:
        """当前 Playwright Page。"""
        return self._page


def _mask_value(selector: LocatorType, value: str) -> str:
    """
        根据已知敏感定位器特征隐藏日志中的输入值。

    覆盖业务密码输入框及当前站点密码门。
    此规则只负责操作日志，不处理截图或 Trace 内容。
    """
    selector_text = str(selector).lower()
    sensitive_markers = ["password","pwd","pw-input"]

    if any(marker in selector_text for marker in sensitive_markers):
        return "******"
    return value

