"""按环境覆盖页面路由与定位器，保持模拟站点默认配置不变。"""

from dataclasses import dataclass

from core.config_manager import ConfigError, ConfigManager


@dataclass(frozen=True)
class PageProfile:
    path: str
    selectors: dict[str, str]
    password_gate_path: str | None = None


def load_profile(name: str, default_path: str) -> PageProfile:
    try:
        pages = ConfigManager.get_settings().raw.get("pages", {})
    except ConfigError:
        pages = {}
    if not isinstance(pages, dict):
        raise ValueError("pages 配置必须是键值对")
    profile = pages.get(name, {})
    if not isinstance(profile, dict):
        raise ValueError(f"pages.{name} 配置必须是键值对")
    path = profile.get("path", default_path)
    selectors = profile.get("selectors", {})
    password_gate_path = profile.get("password_gate_path")
    if not isinstance(path, str) or not path.startswith("/") or path.startswith("//"):
        raise ValueError(f"pages.{name}.path 必须是站内绝对路径")
    if not isinstance(selectors, dict) or any(
        not isinstance(key, str) or not isinstance(value, str) or not value.strip()
        for key, value in selectors.items()
    ):
        raise ValueError(f"pages.{name}.selectors 必须为非空字符串映射")
    if password_gate_path is not None and (
        not isinstance(password_gate_path, str)
        or not password_gate_path.startswith("/")
        or password_gate_path.startswith("//")
    ):
        raise ValueError(f"pages.{name}.password_gate_path 必须是站内绝对路径")
    return PageProfile(path, dict(selectors), password_gate_path)
