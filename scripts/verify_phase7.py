"""本地模拟 Webhook 验收，不向真实飞书发送消息。"""

from collections import Counter
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Lock, Thread
import time
from uuid import uuid4

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from core.config_manager import NotificationConfig  # noqa: E402
from notification.feishu_notifier import FeishuNotifier  # noqa: E402


CASES = '''import os
from pathlib import Path
import pytest

attempts = 0

def test_pass():
    if os.getenv("PHASE7_CORRUPT"):
        (Path(os.environ["PHASE7_RESULTS"]) / "bad-result.json").write_text("invalid json")
    assert True

@pytest.mark.owner("ou_local_owner")
def test_failure():
    raise AssertionError("EXPECTED_PHASE7_FAILURE")

@pytest.fixture
def broken():
    raise RuntimeError("EXPECTED_PHASE7_SETUP_FAILURE")

@pytest.mark.owner("ou_local_owner")
def test_setup_failure(broken):
    raise AssertionError("must not reach body")

@pytest.mark.skip(reason="local verification skip")
def test_skipped():
    pass

def test_flaky():
    global attempts
    attempts += 1
    assert attempts >= 2, "EXPECTED_FIRST_ATTEMPT_FAILURE"
'''


def main() -> int:
    run_dir = PROJECT_ROOT / "reports" / (
        "phase7-" + datetime.now().strftime("%Y%m%d_%H%M%S") + "-" + uuid4().hex[:8]
    )
    run_dir.mkdir(parents=True)
    received: dict[str, list[dict]] = {}
    lock = Lock()
    problems: list[str] = []
    records: list[dict] = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            size = int(self.headers.get("Content-Length", 0))
            payload = json.loads(self.rfile.read(size))
            with lock:
                bucket = received.setdefault(self.path, [])
                bucket.append(payload)
                attempt = len(bucket)
            if self.path == "/timeout":
                time.sleep(0.2)
            status = 503 if self.path == "/retry" and attempt == 1 else 200
            rejected = self.path in ("/reject", "/reject_pass")
            body = json.dumps({"code": 9001 if rejected else 0}).encode()
            try:
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass  # 超时测试会主动关闭客户端连接。

        def log_message(self, format: str, *args: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    origin = f"http://127.0.0.1:{server.server_port}"
    try:
        with TemporaryDirectory(prefix="_phase7_", dir=PROJECT_ROOT / "tests") as folder:
            test_file = Path(folder) / "test_notifications.py"
            test_file.write_text(CASES, encoding="utf-8")
            for profile in ("retry", "reject", "reject_pass", "disabled", "fallback"):
                results_dir = run_dir / profile
                results_dir.mkdir()
                # 确认上次运行及损坏旧文件不会进入本次统计。
                (results_dir / "stale-result.json").write_text("not current run")
                env = os.environ.copy()
                env["UI_TEST_WEBHOOK_URL"] = origin + "/" + profile
                env["PHASE7_RESULTS"] = str(results_dir)
                env.pop("PHASE7_CORRUPT", None)
                if profile == "fallback":
                    env["PHASE7_CORRUPT"] = "1"
                args = [
                    sys.executable, "-m", "pytest", str(test_file), "--env=test",
                    "--reruns=1", "--reruns-delay=0", "-q", "--tb=short",
                    "--alluredir=" + str(results_dir),
                    "--no-notify" if profile == "disabled" else "--notify",
                ]
                if profile in ("disabled", "fallback", "reject_pass"):
                    args.extend(["-k", "test_pass"])
                if profile == "retry":
                    args.extend(["-n", "2"])
                process = subprocess.run(
                    args, cwd=PROJECT_ROOT, env=env,
                    capture_output=True, text=True, timeout=90,
                )
                (run_dir / f"{profile}-pytest.log").write_text(
                    process.stdout + process.stderr, encoding="utf-8",
                )
                expected_exit = 0 if profile in ("disabled", "fallback", "reject_pass") else 1
                if process.returncode != expected_exit:
                    problems.append(f"{profile}: pytest 退出码异常 {process.returncode}")
                notice_file = results_dir / "notification-summary.json"
                notice = json.loads(notice_file.read_text()) if notice_file.exists() else None
                posts = received.get("/" + profile, [])
                record = {"profile": profile, "exit_code": process.returncode,
                          "requests": len(posts), "notification": notice}
                records.append(record)
                if profile == "disabled":
                    if posts or notice is not None:
                        problems.append("禁用通知后仍发送或生成通知摘要")
                    continue
                if notice is None:
                    problems.append(f"{profile}: 缺少通知摘要")
                    continue
                if profile == "reject_pass":
                    if notice["counts"] != {"passed": 1} or notice["delivery"]["success"]:
                        problems.append("成功测试的通知失败状态不正确")
                    if len(posts) != 4 or notice["delivery"]["attempts"] != 4:
                        problems.append("成功测试的通知失败重试次数不正确")
                    continue
                if profile == "fallback":
                    if notice["source"] != "pytest" or notice["counts"] != {"passed": 1}:
                        problems.append("损坏当前结果没有降级到 pytest 统计")
                    if len(posts) != 1 or not notice["delivery"]["success"]:
                        problems.append("降级统计后发送失败")
                    continue
                expected_counts = {"passed": 2, "failed": 1, "broken": 1, "skipped": 1}
                if notice["total"] != 5 or notice["counts"] != expected_counts:
                    problems.append(f"{profile}: 重试去重/状态统计错误")
                if notice["source"] != "allure_current_run":
                    problems.append(f"{profile}: 未使用本次 Allure 结果")
                expected_attempts = 2 if profile == "retry" else 4
                if len(posts) != expected_attempts or notice["delivery"]["attempts"] != expected_attempts:
                    problems.append(f"{profile}: 重试次数或并行去重错误")
                if notice["delivery"]["success"] != (profile == "retry"):
                    problems.append(f"{profile}: 投递状态错误")
                if posts:
                    text = json.dumps(posts[-1], ensure_ascii=False)
                    if text.count('<at id=\\"ou_local_owner\\"></at>') != 1:
                        problems.append(f"{profile}: 失败负责人未正确 @ 或重复 @")
                    if "40.0%" not in text:
                        problems.append(f"{profile}: 通过率错误")
                    if len({json.dumps(p, sort_keys=True) for p in posts}) != 1:
                        problems.append(f"{profile}: 重试期间卡片内容发生变化")

        timeout = FeishuNotifier(NotificationConfig(
            webhook_url=origin + "/timeout", timeout_seconds=0.05,
            max_attempts=2, retry_interval=0,
        )).send({"msg_type": "interactive", "card": {}})
        records.append({"profile": "timeout", "success": timeout.success,
                        "attempts": timeout.attempts, "reason": timeout.reason})
        if timeout.success or timeout.attempts != 2 or timeout.reason != "timeout":
            problems.append("真实 HTTP 读取超时未按预期降级")
    except Exception as exc:
        problems.append(f"验证异常: {type(exc).__name__}: {exc}")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
    report = {
        "mode": "loopback mock webhook only; no real Feishu delivery",
        "run_dir": str(run_dir), "verification_passed": not problems,
        "problems": problems, "scenarios": records,
        "request_counts": dict(Counter({k: len(v) for k, v in received.items()})),
    }
    target = PROJECT_ROOT / "reports/phase7-verification.json"
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
