# -*- coding: utf-8 -*-
"""ScreenshotManager：失败取证管理（PNG / HTML / Trace 三类证据）。

设计要点:
- 按时间戳归档: screenshots/<类型>/<时间戳>/<测试名>/ 目录
- PNG 截图 + HTML 页面源码 + trace.zip 三类证据
- 可选挂载到 Allure（本模块只负责取证，Allure 由 ReportManager 集成）
- 线程安全（xdist 并行时每进程独立取证目录）
"""

from pathlib import Path
from typing import Optional

from playwright.sync_api import BrowserContext, Page

from utils.path_utils import SCREENSHOTS_DIR, ensure_dir
from utils.time_utils import get_now_str, get_datetime_str
from .browser_manager import BrowserManager
from .logger import get_logger

logger = get_logger()


class ScreenshotManager:
    """截图/源码/Trace 三类证据管理器。

    用法::

        mgr = ScreenshotManager(page, context, test_name="test_login")
        mgr.capture_all(reason="登录失败")
        # -> screenshots/png/20260803_112233/test_login_login失败.png
        # -> screenshots/html/...
        # -> screenshots/trace/...
    """

    def __init__(
        self,
        page: Optional[Page] = None,
        context: Optional[BrowserContext] = None,
        test_name: str = "default",
    ) -> None:
        """初始化取证管理器。

        Args:
            page: Playwright Page 对象（截图/HTML 需要）。
            context: BrowserContext 对象（trace 需要）。
            test_name: 测试用例名，用于目录命名。
        """
        self._page = page
        self._context = context
        self._test_name = _safe_name(test_name)
        self._stamp = get_now_str()

    # ------------- 公共 API -------------

    def capture_all(self, reason: str = "failure") -> dict:
        """一键取证：截图 + HTML + Trace。

        Args:
            reason: 失败原因/取证原因，用于文件命名。

        Returns:
            字典: {"png": str, "html": str, "trace": str}，失败项为 None。
        """
        result = {
            "png": self.capture_png(reason),
            "html": self.capture_html(reason),
            "trace": self.capture_trace(reason),
        }
        logger.info(f"取证完成: png={result['png']}, html={result['html']}, trace={result['trace']}")
        return result

    def capture_png(self, reason: str = "failure") -> Optional[str]:
        """截图 PNG。

        Args:
            reason: 截图原因，用于文件名。

        Returns:
            PNG 文件绝对路径；失败返回 None。
        """
        if self._page is None:
            logger.warning("capture_png: 无 Page 对象，跳过截图")
            return None

        save_dir = ensure_dir(SCREENSHOTS_DIR / "png" / self._stamp / self._test_name)
        file_path = save_dir / f"{_safe_name(reason)}_{get_now_str('%H%M%S')}.png"

        try:
            self._page.screenshot(path=str(file_path), full_page=True)
            logger.info(f"截图已保存: {file_path}")
            return str(file_path)
        except Exception as exc:
            logger.warning(f"截图失败: {exc}")
            return None

    def capture_html(self, reason: str = "failure") -> Optional[str]:
        """保存页面 HTML 源码。

        Args:
            reason: 保存原因，用于文件名。

        Returns:
            HTML 文件绝对路径；失败返回 None。
        """
        if self._page is None:
            logger.warning("capture_html: 无 Page 对象，跳过 HTML 保存")
            return None

        save_dir = ensure_dir(SCREENSHOTS_DIR / "html" / self._stamp / self._test_name)
        file_path = save_dir / f"{_safe_name(reason)}_{get_now_str('%H%M%S')}.html"

        try:
            content = self._page.content()
            file_path.write_text(content, encoding="utf-8")
            logger.info(f"页面源码已保存: {file_path}")
            return str(file_path)
        except Exception as exc:
            logger.warning(f"保存页面源码失败: {exc}")
            return None

    def capture_trace(self, reason: str = "failure") -> Optional[str]:
        """保存 Playwright Trace（依赖 BrowserManager 关联的 Context）。

        Args:
            reason: 保存原因，仅用于日志。

        Returns:
            trace.zip 文件绝对路径；失败返回 None。
        """
        if self._context is None:
            logger.warning("capture_trace: 无 BrowserContext 对象，跳过 trace")
            return None

        try:
            mgr = BrowserManager()
            trace_path = mgr.save_trace(self._context)
            logger.info(f"trace 已保存: {trace_path} (reason={reason})")
            return trace_path
        except Exception as exc:
            logger.warning(f"保存 trace 失败: {exc}")
            return None

    def capture_screenshot(self, reason: str = "failure") -> Optional[str]:
        """兼容命名：capture_screenshot() == capture_png()。"""
        return self.capture_png(reason)

    def capture_source(self, reason: str = "failure") -> Optional[str]:
        """兼容命名：capture_source() == capture_html()。"""
        return self.capture_html(reason)

    # ------------- 静态工具 -------------

    @staticmethod
    def get_current_dir(kind: str = "png", test_name: str = "default") -> Path:
        """获取当前测试的证据保存目录（便于 Allure 挂载）。"""
        return ensure_dir(SCREENSHOTS_DIR / kind / get_now_str() / _safe_name(test_name))

    @classmethod
    def cleanup_old(cls, days: int = 7, kinds: tuple = ("png", "html", "trace")) -> int:
        """清理 N 天前的取证文件。

        Args:
            days: 保留天数。
            kinds: 清理的证据类型。

        Returns:
            清理的文件/目录数量。
        """
        import shutil
        import time

        removed = 0
        cutoff = time.time() - days * 86400
        for kind in kinds:
            kind_dir = SCREENSHOTS_DIR / kind
            if not kind_dir.exists():
                continue
            for child in kind_dir.iterdir():
                try:
                    if child.stat().st_mtime < cutoff:
                        if child.is_dir():
                            shutil.rmtree(child)
                        else:
                            child.unlink()
                        removed += 1
                except Exception as exc:
                    logger.warning(f"清理取证文件失败: {child}, {exc}")
        if removed:
            logger.info(f"已清理 {removed} 个 {days} 天前的取证文件")
        return removed


def _safe_name(name: str) -> str:
    """将测试名转换为安全目录/文件名（去除路径分隔符等）。"""
    return "".join(c if c.isalnum() or c in ("_", "-") else "_" for c in name)