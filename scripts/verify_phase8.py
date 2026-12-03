"""验收一键编排：本地模拟站点、真实 HTML 生成及本机 Webhook。"""

from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Lock, Thread
from uuid import uuid4
import xml.etree.ElementTree as ET

PROJECT_ROOT = Path(__file__).resolve().parent.parent

CASES = '''import pytest

def test_pass():
    assert True

@pytest.mark.owner("ou_local_owner")
def test_fail(login_page):
    login_page.open()
    raise AssertionError("EXPECTED_PHASE8_FAILURE")
'''


def main() -> int:
    target = PROJECT_ROOT / "reports" / (
        "phase8-" + datetime.now().strftime("%Y%m%d_%H%M%S") + "-" + uuid4().hex[:8]
    )
    target.mkdir(parents=True)
    profiles = ("local", "unit", "failure", "notify_rejected", "report_failure", "no_tests")
    roots = {profile: target / profile for profile in profiles}
    messages: dict[str, list[dict]] = {}
    problems: list[str] = []
    scenarios: list[dict] = []
    lock = Lock()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            profile = self.path.lstrip("/")
            data = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            with lock:
                messages.setdefault(profile, []).append({
                    "payload": data,
                    "html_exists_at_delivery": any(roots[profile].glob("*/allure-report/index.html")),
                    "junit_exists_at_delivery": any(roots[profile].glob("*/junit.xml")),
                })
            response = json.dumps({"code": 1001 if profile == "notify_rejected" else 0}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response)))
            self.end_headers()
            self.wfile.write(response)

        def log_message(self, format: str, *args: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with TemporaryDirectory(prefix="_phase8_", dir=PROJECT_ROOT / "tests") as folder:
            test_file = Path(folder) / "test_orchestration.py"
            test_file.write_text(CASES, encoding="utf-8")
            for profile in profiles:
                env = os.environ.copy()
                env["UI_TEST_WEBHOOK_URL"] = f"http://127.0.0.1:{server.server_port}/{profile}"
                args = [sys.executable, "scripts/run_tests.py", "--env", "test",
                        "--runs-dir", str(roots[profile])]
                if profile == "local":
                    args += ["--mode", "local", "--workers", "2", "--notify"]
                elif profile == "unit":
                    args += ["--mode", "unit", "--no-notify"]
                elif profile == "failure":
                    args += ["--mode", "local", "--tests", str(test_file), "--notify"]
                else:
                    args += ["--mode", "unit", "--tests", str(test_file)]
                    if profile == "no_tests":
                        args += ["-k", "nothing_matches", "--skip-report", "--no-notify"]
                    else:
                        args += ["-k", "test_pass", "--notify"]
                    if profile == "report_failure":
                        env["JAVA_HOME"] = str(target / "missing-java-runtime")
                process = subprocess.run(
                    args, cwd=PROJECT_ROOT, env=env, capture_output=True,
                    text=True, timeout=180,
                )
                (target / f"{profile}-console.log").write_text(
                    process.stdout + process.stderr, encoding="utf-8",
                )
                summaries = list(roots[profile].glob("*/run-summary.json"))
                if len(summaries) != 1:
                    problems.append(f"{profile}: 缺少唯一运行摘要")
                    continue
                path = summaries[0]
                manifest = json.loads(path.read_text())
                run_dir = path.parent
                expected_exit = {"failure": 1, "report_failure": 1, "no_tests": 5}.get(profile, 0)
                if process.returncode != expected_exit or manifest["exit_code"] != expected_exit:
                    problems.append(f"{profile}: 编排退出码错误")
                if not (run_dir / "pytest.log").is_file() or not (run_dir / "junit.xml").is_file():
                    problems.append(f"{profile}: 缺少日志或 JUnit")
                junit = ET.parse(run_dir / "junit.xml").getroot()
                if profile == "local" and sum(int(s.get("tests", 0)) for s in junit.iter("testsuite")) != 6:
                    problems.append("local: 多 worker 未执行全部 6 个登录用例")
                if (run_dir / "allure-results/notification-summary.json").exists():
                    problems.append(f"{profile}: 子 pytest 错误地启用了通知")
                expected_report = {"report_failure": "failed", "no_tests": "skipped"}.get(profile, "generated")
                if manifest["report"]["status"] != expected_report:
                    problems.append(f"{profile}: 报告阶段状态错误")
                if profile in ("local", "unit", "failure"):
                    if manifest["statistics_source"] != "allure":
                        problems.append(f"{profile}: 正常 Allure 结果未被使用")
                posts = messages.get(profile, [])
                expected_posts = 0 if profile in ("unit", "no_tests") else (4 if profile == "notify_rejected" else 1)
                if len(posts) != expected_posts:
                    problems.append(f"{profile}: 通知次数错误")
                for post in posts:
                    if not post["junit_exists_at_delivery"]:
                        problems.append(f"{profile}: 测试结果写完前就发送了通知")
                    if profile != "report_failure" and not post["html_exists_at_delivery"]:
                        problems.append(f"{profile}: HTML 生成前就发送了通知")
                if profile == "report_failure":
                    if manifest["pytest_exit_code"] != 0:
                        problems.append("report_failure: 原始测试应通过")
                    if posts and posts[0]["payload"]["card"]["header"]["template"] != "red":
                        problems.append("report_failure: 编排异常不应发送绿色卡片")
                if profile == "notify_rejected" and manifest["notification"].get("success") is not False:
                    problems.append("notify_rejected: 通知应失败且保持测试成功退出")
                if profile == "failure":
                    if manifest["pytest_exit_code"] != 1 or manifest["counts"] != {"passed": 1, "failed": 1}:
                        problems.append("failure: 失败测试状态或统计不正确")
                    attachments = list((run_dir / "allure-results").glob("*-attachment.*"))
                    if not any(p.suffix == ".zip" for p in attachments):
                        problems.append("failure: 缺少 Trace 附件")
                scenarios.append({"profile": profile, "requests": len(posts), "summary": manifest})
    except Exception as exc:
        problems.append(f"{type(exc).__name__}: {exc}")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
    result = {"run_dir": str(target), "verification_passed": not problems,
              "problems": problems, "scenarios": scenarios,
              "remote_ci_executed": False}
    (PROJECT_ROOT / "reports/phase8-verification.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8",
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
