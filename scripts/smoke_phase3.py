# -*- coding: utf-8 -*-
"""Phase 3 冒烟验证脚本：验证 BrowserManager + BasePage + ScreenshotManager 完整链路。

运行::

    python scripts/smoke_phase3.py

验证项:
1. ConfigManager 加载配置
2. BrowserManager 启动浏览器 / 创建 Page / 关闭
3. BasePage 基础操作（open_url / fill / click / get_text / wait）
4. ScreenshotManager 取证（PNG + HTML + Trace）
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from core.browser_manager import BrowserManager  # noqa: E402
from core.logger import setup_logger  # noqa: E402
from core.screenshot_manager import ScreenshotManager  # noqa: E402

setup_logger(retention=1)


class _SmokePage:
    """极小 HTML 页面，作为冒烟验证的被测页面。"""

    HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <title>Phase3 Smoke Test</title>
</head>
<body>
    <h1 data-testid="title">Phase3 冒烟测试页面</h1>
    <input data-testid="username" type="text" placeholder="用户名">
    <input data-testid="password" type="password" placeholder="密码">
    <select data-testid="role">
        <option value="admin">管理员</option>
        <option value="tester">测试员</option>
    </select>
    <button data-testid="login-btn" onclick="document.getElementById('result').textContent='登录成功'">登录</button>
    <div data-testid="result" id="result" style="min-height: 20px; min-width: 100px;"></div>
</body>
</html>
"""

    @staticmethod
    def write(file_path: pathlib.Path) -> pathlib.Path:
        file_path.write_text(_SmokePage.HTML, encoding="utf-8")
        return file_path


def main() -> int:
    """执行冒烟验证。"""
    import traceback

    # 准备临时 HTML 文件
    html_file = pathlib.Path("screenshots/_smoke_local.html")
    html_file.parent.mkdir(parents=True, exist_ok=True)
    html_file = _SmokePage.write(html_file)
    html_url = html_file.resolve().as_uri()

    failures = []
    passed = []

    def check(name: str, fn) -> None:
        try:
            fn()
            passed.append(name)
            print(f"  [✓] {name}")
        except Exception as exc:
            failures.append((name, exc))
            print(f"  [✗] {name}: {exc}")
            print(traceback.format_exc())

    print("=" * 60)
    print("Phase 3 冒烟验证开始")
    print("=" * 60)

    # ========== 1. 浏览器生命周期 ==========
    print("\n[1] BrowserManager 生命周期")

    def test_browser_start():
        config = sys.modules["core.config_manager"].ConfigManager
        settings = config.load("dev")
        assert settings.env == "dev", f"env 应为 dev, 实际 {settings.env}"
        BrowserManager.start(settings, browser="chromium", headless=True)
        assert BrowserManager().is_started, "浏览器应已启动"
        page = BrowserManager().new_page("test_smoke")
        assert page is not None, "Page 对象不应为 None"
        BrowserManager.close()

    check("启动浏览器/创建Page/关闭", test_browser_start)

    # ========== 2. BasePage 基础操作 ==========
    print("\n[2] BasePage 基础操作")

    def test_basepage_ops():
        from core.base_page import BasePage

        settings = sys.modules["core.config_manager"].ConfigManager.load("dev")
        BrowserManager.start(settings, headless=True)
        try:
            page = BrowserManager().new_page("test_smoke")
            bp = BasePage(page)

            # 打开本地页面
            bp.open_url(html_url)
            assert "Phase3 Smoke" in bp.get_title(), "页面标题不正确"

            # data-testid 定位 + fill
            bp.fill("^username", "admin")
            bp.fill("^password", "secret123")
            assert bp.get_value("^username") == "admin", "用户名输入不正确"

            # 下拉选择
            bp.select_option("^role", value="tester")
            assert bp.get_value("^role") == "tester", "下拉选择不正确"

            # 点击 + 验证
            bp.click("^login-btn")
            bp.wait_visible("^result")
            assert bp.get_text("^result") == "登录成功", "按钮点击后文本不正确"

            # 其他 API
            assert bp.is_visible("^title"), "标题应可见"
            assert bp.get_attribute("^username", "placeholder") == "用户名", "placeholder 不正确"
        finally:
            BrowserManager.close()

    check("BasePage 完整操作链路", test_basepage_ops)

    # ========== 3. ScreenshotManager 取证 ==========
    print("\n[3] ScreenshotManager 取证")

    def test_screenshot():
        from core.base_page import BasePage

        settings = sys.modules["core.config_manager"].ConfigManager.load("dev")
        BrowserManager.start(settings, headless=True)
        try:
            page = BrowserManager().new_page("test_smoke")
            bp = BasePage(page)
            bp.open_url(html_url)

            # 取证管理器
            ctx = page.context
            sm = ScreenshotManager(page=page, context=ctx, test_name="test_smoke")
            evidence = sm.capture_all(reason="验证失败")

            # 验证 PNG
            assert evidence["png"], "PNG 截图应生成"
            assert pathlib.Path(evidence["png"]).exists(), "PNG 文件存在"
            assert pathlib.Path(evidence["png"]).suffix == ".png", "PNG 扩展名"

            # 验证 HTML
            assert evidence["html"], "HTML 源码应生成"
            assert pathlib.Path(evidence["html"]).exists(), "HTML 文件存在"

            # 验证 Trace
            assert evidence["trace"], "Trace zip 应生成"
            assert pathlib.Path(evidence["trace"]).exists(), "Trace 文件存在"
            assert str(evidence["trace"]).endswith(".zip"), "Trace 扩展名应为 .zip"
        finally:
            BrowserManager.close()

    check("ScreenshotManager PNG+HTML+Trace", test_screenshot)

    # ========== 4. BasePage 截图 API ==========
    print("\n[4] BasePage.screenshot()")

    def test_bp_screenshot():
        from core.base_page import BasePage

        settings = sys.modules["core.config_manager"].ConfigManager.load("dev")
        BrowserManager.start(settings, headless=True)
        try:
            page = BrowserManager().new_page("test_smoke")
            bp = BasePage(page)
            bp.open_url(html_url)

            shot_path = pathlib.Path("screenshots/_smoke_bp.png")
            bp.screenshot(shot_path)
            assert shot_path.exists(), "BasePage 截图文件应存在"

            # 无 path 返回 bytes
            data = bp.screenshot()
            assert isinstance(data, bytes) and len(data) > 0, "截图 bytes 应非空"
        finally:
            BrowserManager.close()

    check("BasePage 截图 API", test_bp_screenshot)

    # ========== 结果汇总 ==========
    print("\n" + "=" * 60)
    print(f"验证通过: {len(passed)}/{len(passed) + len(failures)}")
    if failures:
        print("失败项:")
        for name, exc in failures:
            print(f"  - {name}: {exc}")
        print("\n冒烟验证失败 ✗")
        return 1
    print("冒烟验证全部通过 ✓")
    return 0


if __name__ == "__main__":
    sys.exit(main())