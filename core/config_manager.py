# -*- coding: utf-8 -*-
"""ConfigManager：环境配置加载、合并与全局访问。"""
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Optional

from utils.path_utils import CONFIG_DIR
from utils.yaml_utils import YamlUtils

from .logger import get_logger

logger = get_logger()

# 支持的运行环境
SUPPORTED_ENVS = ("dev", "test", "staging", "prod")
DEFAULT_ENV = "dev"


class ConfigError(Exception):
    """配置加载异常。"""


@dataclass(frozen=True)
class BrowserConfig:
    """浏览器配置。"""
    type: str = "chromium"
    headless: bool = True
    viewport: Dict[str, int] = field(default_factory=lambda: {"width": 1920, "height": 1080})
    device_scale_factor: int = 1
    locale: str = "zh-CN"
    timezone_id: str = "Asia/Shanghai"
    proxy: Optional[Dict[str, str]] = None
    download_path: str = "downloads"
    args: list = field(default_factory=list)


@dataclass(frozen=True)
class TimeoutConfig:
    """超时配置（秒）。"""
    global_: int = 60
    page_load: int = 30
    element_wait: int = 10
    navigation: int = 30

    # global 是关键字，用 global_ 存储
    @property
    def global_timeout(self) -> int:
        return self.global_


@dataclass(frozen=True)
class NotificationConfig:
    """飞书通知配置。"""
    enabled: bool = False
    webhook_url: str = field(default="", repr=False)
    project_name: str = "UI自动化测试平台"
    owners: list = field(default_factory=list)
    max_attempts: int = 4  # 首次发送 + 最多 3 次重试。
    timeout_seconds: float = 5.0
    retry_interval: float = 0.5
    report_url: str = ""


@dataclass(frozen=True)
class ReportConfig:
    """报告配置。"""
    allure_results: str = "reports/allure-results"
    allure_report: str = "reports/allure-report"


@dataclass(frozen=True)
class AuthConfig:
    """页面 HTTP 认证（Basic Auth）配置。"""
    enabled: bool = False
    username: str = ""
    password: str = ""


@dataclass(frozen=True)
class Settings:
    """全局配置对象（不可变，线程安全）。"""
    env: str
    base_url: str
    browser: BrowserConfig
    timeout: TimeoutConfig
    api_base_url: str
    api_timeout: int
    accounts: Dict[str, Any]
    notification: NotificationConfig
    report: ReportConfig
    auth: AuthConfig

    # 原始配置字典，便于扩展访问
    raw: Dict[str, Any] = field(default_factory=dict)


class ConfigManager:
    """环境配置管理器（单例）。

    优先级：pytest 命令行 --env > 环境变量 UI_TEST_ENV > 默认 dev。

    用法::

        settings = ConfigManager.get_settings()
        settings.base_url
        settings.browser.headless
    """

    _instance: Optional["ConfigManager"] = None
    _settings: Optional[Settings] = None

    def __new__(cls) -> "ConfigManager":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self) -> None:
        # 避免重复初始化
        if getattr(self, "_initialized", False):
            return
        self._initialized = True
        self._settings = None

    # ---------- 公共 API ----------

    @classmethod
    def reset(cls) -> None:
        """重置单例（测试隔离用）。"""
        cls._instance = None
        cls._settings = None

    @classmethod
    def load(cls, env: Optional[str] = None) -> Settings:
        """加载指定环境配置。

        Args:
            env: 环境名（dev/test/staging/prod），None 时按优先级自动判断。

        Returns:
            Settings 配置对象。

        Raises:
            ConfigError: 环境不支持或配置文件缺失/格式错误。
        """
        instance = cls()
        effective_env = instance._resolve_env(env)
        instance._settings = instance._build_settings(effective_env)
        logger.info(f"配置加载完成: env={effective_env}, base_url={instance._settings.base_url}")
        return instance._settings

    @classmethod
    def get_settings(cls) -> Settings:
        """获取已加载的配置。

        Returns:
            Settings 配置对象。

        Raises:
            ConfigError: 尚未调用 load()。
        """
        instance = cls()
        if instance._settings is None:
            raise ConfigError(
                "配置尚未加载，请先调用 ConfigManager.load(env) "
                "或在 conftest.py 中初始化。"
            )
        return instance._settings

    # ---------- 私有方法 ----------

    def _resolve_env(self, env: Optional[str]) -> str:
        """确定运行环境。优先级：参数 > 环境变量 > 默认。"""
        if env is not None:
            effective = env
        else:
            effective = os.getenv("UI_TEST_ENV", DEFAULT_ENV)

        effective = effective.strip().lower()
        if effective not in SUPPORTED_ENVS:
            raise ConfigError(
                f"不支持的环境 '{effective}'，可选: {', '.join(SUPPORTED_ENVS)}"
            )
        return effective

    def _build_settings(self, env: str) -> Settings:
        """根据环境构建 Settings。"""
        config_path = CONFIG_DIR / f"{env}.yaml"
        raw = YamlUtils.safe_load(config_path)
        local_path = CONFIG_DIR / f"{env}.local.yaml"
        if local_path.is_file():
            raw = YamlUtils.deep_merge(raw, YamlUtils.safe_load(local_path))
        raw = YamlUtils.resolve_env_placeholders(raw)
        raw["base_url"] = os.getenv("UI_TEST_BASE_URL", raw["base_url"])

        # 环境变量覆盖：敏感配置走 CI Secret
        raw.setdefault("notification", {})["webhook_url"] = os.getenv(
            "UI_TEST_WEBHOOK_URL", raw.get("notification", {}).get("webhook_url", "")
        )

        # 页面认证（Basic Auth）：用户名/密码支持环境变量注入
        auth_raw = raw.get("auth", {})
        auth_cfg = {
            "enabled": bool(auth_raw.get("enabled", False)),
            "username": os.getenv("UI_TEST_AUTH_USERNAME", auth_raw.get("username", "")),
            "password": os.getenv("UI_TEST_AUTH_PASSWORD", auth_raw.get("password", "")),
        }

        settings = Settings(
            env=env,
            base_url=raw["base_url"],
            browser=BrowserConfig(**raw.get("browser", {})),
            timeout=self._build_timeout(raw.get("timeout", {})),
            api_base_url=raw.get("api", {}).get("base_url", ""),
            api_timeout=int(raw.get("api", {}).get("timeout", 15)),
            accounts=raw.get("accounts", {}),
            notification=NotificationConfig(**raw.get("notification", {})),
            report=ReportConfig(**raw.get("report", {})),
            auth=AuthConfig(**auth_cfg),
            raw=raw,
        )
        return settings

    @staticmethod
    def _build_timeout(config: Dict[str, Any]) -> TimeoutConfig:
        """构建超时配置，兼容字段名。"""
        defaults = {
            "global": 60,
            "page_load": 30,
            "element_wait": 10,
            "navigation": 30,
        }
        merged = {**defaults, **config}
        return TimeoutConfig(
            global_=int(merged["global"]),
            page_load=int(merged["page_load"]),
            element_wait=int(merged["element_wait"]),
            navigation=int(merged["navigation"]),
        )
