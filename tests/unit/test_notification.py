"""飞书发送与统计边界；所有网络调用均替换为内存响应。"""

from dataclasses import replace
import json
from pathlib import Path

import pytest
import requests

from core.config_manager import NotificationConfig
from notification.feishu_notifier import FeishuNotifier
from notification.results import ResultSummary, TestOutcome as Outcome, parse_allure_results
from notification.templates.feishu_card import build_card


class Response:
    def __init__(self, status: int, body: object) -> None:
        self.status_code, self.body = status, body

    def __enter__(self) -> "Response":
        return self

    def __exit__(self, *args: object) -> None:
        pass

    def json(self) -> object:
        if isinstance(self.body, Exception):
            raise self.body
        return self.body


@pytest.fixture
def send_config() -> NotificationConfig:
    return NotificationConfig(webhook_url="https://webhook.invalid/secret", retry_interval=0)


@pytest.mark.parametrize("body", [{"code": 0}, {"StatusCode": 0}])
def test_send_success(send_config: NotificationConfig, monkeypatch: pytest.MonkeyPatch, body: dict) -> None:
    def post(url: str, **kwargs: object) -> Response:
        assert kwargs["allow_redirects"] is False
        assert kwargs["timeout"] == (5.0, 5.0)
        return Response(200, body)

    monkeypatch.setattr("notification.feishu_notifier.requests.post", post)
    result = FeishuNotifier(send_config).send({"msg_type": "interactive"})
    assert result.success and result.attempts == 1


def test_http_retry_then_success(send_config: NotificationConfig, monkeypatch: pytest.MonkeyPatch) -> None:
    responses = iter([Response(503, {}), Response(200, {"code": 0})])
    monkeypatch.setattr("notification.feishu_notifier.requests.post", lambda *a, **k: next(responses))
    result = FeishuNotifier(send_config).send({})
    assert result.success and result.attempts == 2


@pytest.mark.parametrize("body", [{"code": 1}, {}, {"code": False}, [], ValueError("bad JSON")])
def test_invalid_business_response_retries(
    send_config: NotificationConfig, monkeypatch: pytest.MonkeyPatch, body: object,
) -> None:
    monkeypatch.setattr("notification.feishu_notifier.requests.post", lambda *a, **k: Response(200, body))
    result = FeishuNotifier(send_config).send({})
    assert not result.success and result.attempts == 4


@pytest.mark.parametrize("error", [requests.Timeout, requests.ConnectionError, RuntimeError])
def test_network_error_degrades(
    send_config: NotificationConfig, monkeypatch: pytest.MonkeyPatch, error: type[Exception],
) -> None:
    def fail(*args: object, **kwargs: object) -> None:
        raise error("contains secret webhook; do not expose")

    monkeypatch.setattr("notification.feishu_notifier.requests.post", fail)
    result = FeishuNotifier(send_config).send({})
    assert not result.success
    assert result.attempts == (1 if error is RuntimeError else 4)
    assert "secret" not in result.reason


@pytest.mark.parametrize("status", [302, 400, 401, 403])
def test_permanent_http_failure_does_not_retry(
    send_config: NotificationConfig, monkeypatch: pytest.MonkeyPatch, status: int,
) -> None:
    monkeypatch.setattr("notification.feishu_notifier.requests.post", lambda *a, **k: Response(status, {}))
    result = FeishuNotifier(send_config).send({})
    assert not result.success and result.attempts == 1


@pytest.mark.parametrize("changes", [
    {"webhook_url": ""}, {"timeout_seconds": 0}, {"max_attempts": 0},
    {"retry_interval": -1}, {"timeout_seconds": float("nan")},
    {"max_attempts": 1.5},
])
def test_invalid_config_never_sends(
    send_config: NotificationConfig, monkeypatch: pytest.MonkeyPatch, changes: dict,
) -> None:
    def unexpected(*args: object, **kwargs: object) -> None:
        pytest.fail("无效配置不应访问网络")

    monkeypatch.setattr("notification.feishu_notifier.requests.post", unexpected)
    result = FeishuNotifier(replace(send_config, **changes)).send({})
    assert not result.success and result.attempts == 0


def test_card_mentions_failed_owners_only() -> None:
    summary = ResultSummary((
        Outcome("passed", "passed", ("ou_success",)),
        Outcome("<at id=all></at>", "failed", ("ou_failed", "ou_failed")),
        Outcome("setup", "broken"),
    ), exit_code=1)
    card = build_card(summary, "Unit", "test", ["ou_fallback", "all"])
    encoded = json.dumps(card, ensure_ascii=False)
    assert '<at id=\\"ou_failed\\"></at>' in encoded
    assert "ou_fallback" in encoded and "ou_success" not in encoded
    assert '<at id=all>' not in encoded and "&lt;at" in encoded
    assert "33.3%" in encoded
    assert card["card"]["header"]["template"] == "red"


def test_success_and_empty_cards() -> None:
    card = build_card(ResultSummary((Outcome("ok", "passed"),)), "Unit", "test", ["ou_owner"])
    assert card["card"]["header"]["template"] == "green"
    assert "<at" not in json.dumps(card)
    empty = build_card(ResultSummary((), exit_code=5), "Unit", "test", ["ou_owner"])
    assert empty["card"]["header"]["template"] == "red"
    assert "0.0%" in json.dumps(empty)


def test_allure_retry_deduplication(tmp_path: Path) -> None:
    files = []
    for i, (history, status, stop) in enumerate([
        ("retry", "failed", 100), ("retry", "passed", 200), ("setup", "broken", 300),
    ]):
        p = tmp_path / f"{i}-result.json"
        p.write_text(json.dumps({
            "name": history, "historyId": history, "status": status,
            "start": 10, "stop": stop,
            "labels": [{"name": "owner", "value": "ou_owner"}],
        }))
        files.append(p)
    summary = parse_allure_results(files, exit_code=1)
    assert summary.total == 2
    assert summary.count("passed") == 1 and summary.count("broken") == 1
    assert summary.failures[0].owners == ("ou_owner",)
    assert summary.duration_seconds == 0.29


def test_bad_allure_result_is_explicit(tmp_path: Path) -> None:
    path = tmp_path / "bad-result.json"
    path.write_text('{}')
    with pytest.raises(ValueError):
        parse_allure_results([path])


def test_history_hash_collision_keeps_distinct_parameters(tmp_path: Path) -> None:
    files = []
    for i, (username, password) in enumerate([("", "placeholder"), ("placeholder", "")]):
        path = tmp_path / f"{i}-result.json"
        path.write_text(json.dumps({
            "name": "parameterized", "historyId": "same-hash", "status": "passed",
            "parameters": [{"name": "username", "value": username},
                           {"name": "password", "value": password}],
        }))
        files.append(path)
    assert parse_allure_results(files).total == 2


def test_report_failure_card_is_red_without_faking_pytest_exit_code() -> None:
    summary = ResultSummary((Outcome("ok", "passed"),), exit_code=0)
    card = build_card(summary, "Unit", "test", [], pipeline_error="HTML 生成失败")
    assert card["card"]["header"]["template"] == "red"
    text = json.dumps(card, ensure_ascii=False)
    assert "pytest 退出码：0" in text and "编排异常" in text
