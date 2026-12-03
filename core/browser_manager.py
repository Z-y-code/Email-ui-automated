# -*- coding: utf-8 -*-
"""BrowserManager：浏览器生命周期管理（单例）。

设计要点:
- 三引擎支持: chromium / firefox / webkit（由配置驱动，可命令行覆盖）
- headless 开关: 配置 + 运行时参数覆盖
- 每测试独立 Context（天然并行安全），trace 按测试名归档
- start() / new_page(test_name) / close() 统一生命周期，防僵尸进程
- trace 管理: 每 Context 独立 trace 文件，由 ScreenshotManager 决定保留/清理
"""

from pathlib import Path
from typing import Dict, List, Optional

from playwright.sync_api import (
    Browser,
    BrowserContext,
    Page,
    Playwright,
    sync_playwright,
)

from utils.path_utils import PROJECT_ROOT, SCREENSHOTS_DIR, ensure_dir
from utils.time_utils import get_now_str
from .config_manager import BrowserConfig, ConfigManager, Settings
from .logger import get_logger

logger = get_logger()


# 浏览器引擎映射（配置名->playwright 子模块）
_BROWSER_MAP = {
    "chromium": "chromium",
    "firefox": "firefox",
    "webkit": "webkit",
}


class BrowserError(Exception):
    """浏览器异常。"""


class BrowserManager:
    """浏览器管理器（单例）。

    用法::

        mgr = BrowserManager.start()          # 启动浏览器
        page = mgr.new_page("test_login")     # 每测试一个独立 Context+Page
        # ... 执行测试 ...
        mgr.close()                           # 关闭浏览器（幂等）
    """

    _instance: Optional["BrowserManager"] = None

    def __new__(cls, *args, **kwargs) -> "BrowserManager":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self) -> None:
        if getattr(self, "_initialized", False):
            return
        self._initialized = True
        self._pw: Optional[Playwright] = None
        self._browser: Optional[Browser] = None
        self._contexts: List[BrowserContext] = []
        # 记录每个 Context 的 trace 目录与下载目录，用于关闭/清理
        self._context_meta: Dict[int, Dict[str, str]] = {}
        self._settings: Optional[Settings] = None
        self._started = False

    # ------------- 公共 API -------------

    @classmethod
    def start(
        cls,
        settings: Optional[Settings] = None,
        *,
        browser: Optional[str] = None,
        headless: Optional[bool] = None,
    ) -> "BrowserManager":
        """启动浏览器。

        Args:
            settings: 配置对象，默认取 ConfigManager.get_settings()。
            browser: 覆盖浏览器引擎（如 pytest --browser=firefox）。
            headless: 覆盖无头模式（如 pytest --headed 时传 False）。

        Returns:
            BrowserManager 实例。

        Raises:
            BrowserError: 引擎不支持、启动失败或重复启动。
        """
        instance = cls()
        if instance._started:
            raise BrowserError("BrowserManager 已启动，请勿重复调用 start()")

        instance._settings = settings or ConfigManager.get_settings()
        cfg = instance._settings.browser

        # 优先级: 命令行 > 配置
        engine = (browser or cfg.type).strip().lower()
        if engine not in _BROWSER_MAP:
            raise BrowserError(
                f"不支持的浏览器引擎 '{engine}'，可选: {', '.join(_BROWSER_MAP)}"
            )

        is_headless = headless if headless is not None else cfg.headless

        # 代理参数（配置可为 None）
        proxy_cfg = cfg.proxy if cfg.proxy else None

        instance._pw = sync_playwright().start()
        try:
            launcher = getattr(instance._pw, _BROWSER_MAP[engine])
            instance._browser = launcher.launch(
                headless=is_headless,
                args=cfg.args or None,
                proxy=proxy_cfg,
            )
        except Exception as exc:
            instance._pw.stop()
            instance._pw = None
            raise BrowserError(f"启动浏览器失败: [{engine}]: {exc}") from exc

        instance._started = True
        logger.info(
            f"浏览器启动成功: engine={engine}, headless={is_headless}, "
            f"proxy={proxy_cfg}, viewport={cfg.viewport}"
        )
        return instance

    def new_page(self, test_name: str = "default") -> Page:
        """创建独立 Context + Page（每测试调用一次，并行安全）。

        Args:
            test_name: 测试用例名，用于 trace 文件归档命名。

        Returns:
            Playwright Page 对象。

        Raises:
            BrowserError: 浏览器未启动。
        """
        if not self._started or self._browser is None:
            raise BrowserError("浏览器未启动，请先调用 start()")

        cfg: BrowserConfig = self._settings.browser

        # trace 目录: screenshots/trace/<时间戳>/<测试名>/
        run_stamp = get_now_str()
        trace_dir = ensure_dir(
            SCREENSHOTS_DIR / "trace" / run_stamp / _safe_name(test_name)
        )

        # 下载目录: 相对路径基于项目根目录，自动创建
        download_path = cfg.download_path or "downloads"
        download_dir = Path(download_path)
        if not download_dir.is_absolute():
            download_dir = PROJECT_ROOT / download_dir
        download_dir = ensure_dir(download_dir)

        # HTTP 认证凭据（Basic Auth）：开启密码验证后，先认证再进入页面
        http_credentials: Optional[Dict[str, str]] = None
        auth_cfg = self._settings.auth
        if auth_cfg.enabled and auth_cfg.password:
            http_credentials = {
                "username": auth_cfg.username or "",
                "password": auth_cfg.password,
            }
            logger.debug(f"启用 HTTP 认证: username={auth_cfg.username or '(空)'}")

        context: BrowserContext = self._browser.new_context(
            viewport={"width": cfg.viewport["width"], "height": cfg.viewport["height"]},
            locale=cfg.locale,
            timezone_id=cfg.timezone_id,
            accept_downloads=True,
            http_credentials=http_credentials,
        )

        # 记录该 Context 的元信息（用于关闭 trace / 清理）
        self._context_meta[id(context)] = {
            "trace_dir": str(trace_dir),
            "download_dir": str(download_dir),
            "test_name": test_name,
        }

        # 开启 trace
        context.tracing.start(screenshots=True, snapshots=True, sources=True)

        # 默认超时（毫秒）
        context.set_default_timeout(self._settings.timeout.global_timeout * 1000)

        page = context.new_page()
        page.set_default_timeout(self._settings.timeout.global_timeout * 1000)

        self._contexts.append(context)
        logger.debug(f"新页面已创建: test_name={test_name}, trace_dir={trace_dir}")
        return page

    def save_trace(
        self,
        context: BrowserContext,
        target_dir: Optional[str | Path] = None,
    ) -> Optional[str]:
        """停止并保存 Trace，重复调用返回首次保存的路径。

        已丢弃的 Trace 返回 None。
        首次保存成功后，后续 target_dir 不再改变保存位置。
        """
        meta = self._context_meta.get(id(context))
        if meta is None:
            logger.warning("save_trace: 未找到 Context 元信息")
            return None

        trace_state = meta.get("trace_state", "recording")
        if trace_state == "saved":
            return meta.get("trace_path")
        if trace_state == "discarded":
            return None

        trace_dir = (
            Path(target_dir)
            if target_dir is not None
            else Path(meta["trace_dir"])
        )
        trace_file = trace_dir / "trace.zip"

        try:
            ensure_dir(trace_file.parent)
            context.tracing.stop(path=str(trace_file))
        except Exception as exc:
            logger.warning(f"保存 Trace 失败: {exc}")
            return None

        meta["trace_state"] = "saved"
        meta["trace_path"] = str(trace_file)
        logger.info(f"Trace 已保存: {trace_file}")
        return str(trace_file)

    def discard_trace(self, context: BrowserContext) -> None:
        """停止并丢弃正在录制的 Trace，重复调用不再操作。

        已保存的 Trace 保留，不删除证据文件。
        """
        meta = self._context_meta.get(id(context))
        if meta is None:
            logger.warning("discard_trace: 未找到 Context 元信息")
            return

        if meta.get("trace_state", "recording") != "recording":
            return

        try:
            context.tracing.stop()
        except Exception as exc:
            logger.warning(f"丢弃 Trace 失败: {exc}")
            return

        meta["trace_state"] = "discarded"
        logger.debug("Trace 已丢弃")

    def stop_trace(self, context: BrowserContext) -> Optional[str]:
        """停止 trace 并保存到默认位置。兼容旧命名。"""
        return self.save_trace(context)

    @classmethod
    def close(cls) -> None:
        """关闭浏览器（幂等，可多次调用）。

        类方法：可直接 ``BrowserManager.close()`` 调用（单例）。
        """
        instance = cls()
        if not instance._started:
            return

        # 对仍在录制的 Trace 兜底保存，然后关闭所有 Context。
        for ctx in instance._contexts:
            try:
                instance.save_trace(ctx)
                ctx.close()
            except Exception as exc:
                logger.warning(f"关闭 context 异常: {exc}")
        instance._contexts.clear()
        instance._context_meta.clear()

        if instance._browser is not None:
            try:
                instance._browser.close()
            except Exception as exc:
                logger.warning(f"关闭浏览器异常: {exc}")
        instance._browser = None

        if instance._pw is not None:
            try:
                instance._pw.stop()
            except Exception as exc:
                logger.warning(f"关闭 Playwright 异常: {exc}")
            instance._pw = None

        instance._started = False
        logger.info("浏览器已关闭")

    # ------------- 属性 -------------

    @property
    def is_started(self) -> bool:
        """浏览器是否已启动。"""
        return self._started

    @property
    def contexts(self) -> List[BrowserContext]:
        """当前活跃的 Context 列表。"""
        return list(self._contexts)


def _safe_name(name: str) -> str:
    """将测试名转换为安全目录名（去除路径分隔符等）。"""
    return "".join(c if c.isalnum() or c in ("_", "-") else "_" for c in name)


# 兼容旧用法，模块级便捷入口
def get_browser_manager() -> "BrowserManager":
    """获取 BrowserManager 单例（未启动时返回实例，需手动 start）。"""
    return BrowserManager()