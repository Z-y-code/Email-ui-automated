"""运行本地故障注入，验证 Allure 原始结果并生成、渲染 HTML 报告。"""

from collections import Counter
import argparse
from datetime import datetime
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
from threading import Thread
from typing import Any, Iterator
from uuid import uuid4

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from playwright.sync_api import sync_playwright  # noqa: E402

from core.report_manager import ReportManager  # noqa: E402
from scripts.verify_phase54 import main as verify_evidence  # noqa: E402


def attachments(value: Any) -> Iterator[dict[str, Any]]:
    if isinstance(value, dict):
        yield from value.get("attachments", [])
        for key, child in value.items():
            if key != "attachments":
                yield from attachments(child)
    elif isinstance(value, list):
        for child in value:
            yield from attachments(child)


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        pass


def main(reuse: Path | None = None) -> int:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = reuse.resolve() if reuse else (
        PROJECT_ROOT / "reports" / f"phase6-{stamp}-{uuid4().hex[:8]}"
    )
    results_dir = run_dir / "allure-results"
    problems: list[str] = []
    summary: dict[str, Any] = {"run_dir": str(run_dir), "problems": problems}
    try:
        if reuse is None and verify_evidence(results_dir) != 0:
            raise RuntimeError("Phase 5.4 回归验证失败")
        results = [json.loads(p.read_text()) for p in results_dir.glob("*-result.json")]
        containers = [json.loads(p.read_text()) for p in results_dir.glob("*-container.json")]
        statuses = dict(Counter(r["status"] for r in results))
        summary["statuses"] = statuses
        if statuses != {"passed": 6, "failed": 2, "broken": 1}:
            problems.append(f"Allure 状态计数不符: {statuses}")
        for result in results:
            if result.get("stop", 0) < result.get("start", 0) or not result.get("start"):
                problems.append("缺少有效执行时间")
            if "test_login#" in result.get("fullName", ""):
                if not result.get("steps") or not result.get("description"):
                    problems.append(f"缺少步骤或说明: {result['name']}")
            if result["status"] in ("failed", "broken"):
                related = [c for c in containers if result["uuid"] in c.get("children", [])]
                files = list(attachments(result))
                for container in related:
                    files.extend(attachments(container))
                names = {a["name"] for a in files}
                kinds = {a.get("type") for a in files}
                if not {"text/html", "application/zip", "text/plain"}.issubset(kinds):
                    problems.append(f"缺少失败附件: {result['name']}")
                if "test_png_failure" not in result["fullName"] and "image/png" not in kinds:
                    problems.append(f"缺少截图附件: {result['name']}")
                if not any("错误日志" in name for name in names):
                    problems.append(f"缺少错误日志: {result['name']}")
        all_attachments = [a for obj in results + containers for a in attachments(obj)]
        for attachment in all_attachments:
            path = results_dir / attachment["source"]
            if not path.is_file() or path.stat().st_size == 0:
                problems.append(f"附件文件不存在或为空: {attachment['source']}")
        summary["attachment_count"] = len(all_attachments)
        environment = (results_dir / "environment.properties").read_text()
        if "Environment=test" not in environment or "Browser=chromium" not in environment:
            problems.append("环境信息错误")
        if problems:
            raise RuntimeError("Allure 原始结果校验失败")

        output = ReportManager(results_dir).generate(run_dir / "allure-report", clean=True)
        summary["html_report"] = str(output / "index.html")
        server = ThreadingHTTPServer(
            ("127.0.0.1", 0), partial(QuietHandler, directory=str(output)),
        )
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(headless=True)
                try:
                    page = browser.new_page(viewport={"width": 1440, "height": 1000})
                    page.goto(f"http://127.0.0.1:{server.server_port}")
                    page.get_by_text("test cases", exact=False).first.wait_for()
                    page.screenshot(path=str(run_dir / "allure-overview.png"), full_page=True)
                    summary["browser_title"] = page.title()
                    if "Allure" not in page.title():
                        problems.append("报告页面标题错误")
                finally:
                    browser.close()
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)
    except Exception as exc:
        problems.append(str(exc))
    summary["verification_passed"] = not problems
    target = PROJECT_ROOT / "reports/phase6-verification.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 1 if problems else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reuse", type=Path, help="复用指定运行目录，仅验证报告，不重跑浏览器测试")
    sys.exit(main(parser.parse_args().reuse))
