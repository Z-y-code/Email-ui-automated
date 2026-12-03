"""Allure 结果解析与通知统计，不读取账号密码或错误堆栈。"""

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True)
class TestOutcome:
    name: str
    status: str
    owners: tuple[str, ...] = ()


@dataclass(frozen=True)
class ResultSummary:
    tests: tuple[TestOutcome, ...]
    exit_code: int = 0
    duration_seconds: float = 0.0

    def count(self, status: str) -> int:
        return sum(test.status == status for test in self.tests)

    @property
    def total(self) -> int:
        return len(self.tests)

    @property
    def pass_rate(self) -> float:
        """成功数 / 全部用例数，跳过也计入分母；空集合返回 0。"""
        return self.count("passed") / self.total * 100 if self.total else 0.0

    @property
    def failures(self) -> tuple[TestOutcome, ...]:
        return tuple(t for t in self.tests if t.status not in ("passed", "skipped"))

    @property
    def has_failure(self) -> bool:
        return self.exit_code != 0 or bool(self.failures)


def parse_allure_results(files: Iterable[Path], exit_code: int = 0) -> ResultSummary:
    """相同测试身份（historyId + 参数）的重试只取最后结果。"""
    latest: dict[str, tuple[tuple[int, int, str], dict]] = {}
    for path in sorted(files):
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("name"), str):
            raise ValueError("Allure 测试结果缺少名称")
        status = data.get("status")
        if status not in ("passed", "failed", "broken", "skipped", "unknown"):
            raise ValueError("Allure 测试结果状态无效")
        # 旧版 Allure 的 hash 直接拼接参数值，空值/不同分割可能发生碰撞。
        # 参数名称和值共同构成身份，避免把不同参数用例误当成重试。
        identity = data.get("historyId") or data.get("uuid") or str(path)
        parameters = sorted(
            (str(p.get("name", "")), json.dumps(p.get("value"), sort_keys=True))
            for p in data.get("parameters", [])
            if isinstance(p, dict) and not p.get("excluded")
        )
        key = json.dumps([identity, data.get("fullName", ""), parameters])
        order = (int(data.get("stop", 0)), path.stat().st_mtime_ns, str(path))
        if key not in latest or order > latest[key][0]:
            latest[key] = (order, data)
    tests = []
    starts, stops = [], []
    for _, data in latest.values():
        owners = tuple(
            label["value"] for label in data.get("labels", [])
            if label.get("name") == "owner" and isinstance(label.get("value"), str)
        )
        tests.append(TestOutcome(data["name"], data["status"], owners))
        starts.append(int(data.get("start", 0)))
        stops.append(int(data.get("stop", 0)))
    duration = max(0, max(stops) - min(starts)) / 1000 if tests else 0.0
    return ResultSummary(tuple(tests), exit_code, duration)
