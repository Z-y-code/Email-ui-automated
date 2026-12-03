"""飞书 Webhook 发送；有界重试、超时，任何发送异常均降级。"""

from dataclasses import dataclass
import math
import time
from urllib.parse import urlsplit

import requests

from core.config_manager import NotificationConfig
from core.logger import get_logger

logger = get_logger()


@dataclass(frozen=True)
class SendResult:
    success: bool
    attempts: int
    reason: str


class FeishuNotifier:
    def __init__(self, config: NotificationConfig) -> None:
        self.config = config

    def send(self, payload: dict) -> SendResult:
        """最多发送 max_attempts 次；不记录 Webhook、响应正文或请求异常文本。"""
        try:
            cfg = self.config
            url = urlsplit(cfg.webhook_url)
            if url.scheme not in ("http", "https") or not url.netloc:
                return SendResult(False, 0, "invalid_webhook")
            if type(cfg.max_attempts) is not int or not 1 <= cfg.max_attempts <= 5:
                return SendResult(False, 0, "invalid_attempts")
            if not math.isfinite(cfg.timeout_seconds) or not 0 < cfg.timeout_seconds <= 30:
                return SendResult(False, 0, "invalid_timeout")
            if not math.isfinite(cfg.retry_interval) or not 0 <= cfg.retry_interval <= 5:
                return SendResult(False, 0, "invalid_retry_interval")
        except Exception:
            return SendResult(False, 0, "invalid_config")

        reason = "unknown"
        for attempt in range(1, cfg.max_attempts + 1):
            retry = True
            try:
                with requests.post(
                    cfg.webhook_url, json=payload,
                    timeout=(cfg.timeout_seconds, cfg.timeout_seconds),
                    allow_redirects=False,
                ) as response:
                    if response.status_code == 200:
                        data = response.json()
                        code = data.get("code", data.get("StatusCode")) if isinstance(data, dict) else None
                        if type(code) is int and code == 0:
                            return SendResult(True, attempt, "ok")
                        reason = "business_error"
                    else:
                        reason = f"http_{response.status_code}"
                        retry = response.status_code >= 500 or response.status_code in (408, 429)
            except requests.Timeout:
                reason = "timeout"
            except requests.RequestException:
                reason = "network_error"
            except (ValueError, TypeError):
                reason = "invalid_response"
            except Exception:
                return SendResult(False, attempt, "unexpected_error")
            logger.warning(f"飞书通知未发送成功: attempt={attempt}, reason={reason}")
            if not retry or attempt == cfg.max_attempts:
                return SendResult(False, attempt, reason)
            try:
                time.sleep(min(cfg.retry_interval * 2 ** (attempt - 1), 5))
            except Exception:
                return SendResult(False, attempt, "retry_interrupted")
        return SendResult(False, cfg.max_attempts, reason)
