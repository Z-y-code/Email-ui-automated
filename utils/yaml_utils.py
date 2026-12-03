# -*- coding: utf-8 -*-
"""YAML 读写与安全加载工具。"""
import os
from pathlib import Path
from typing import Any, Dict

import yaml


class YamlUtils:
    """YAML 文件读取工具类。"""

    @staticmethod
    def safe_load(file_path: str | Path) -> Dict[str, Any]:
        """安全加载 YAML 文件。

        Args:
            file_path: YAML 文件路径。

        Returns:
            解析后的字典。

        Raises:
            FileNotFoundError: 文件不存在。
            yaml.YAMLError: 文件格式错误。
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"YAML 配置文件不存在: {path}")

        with open(path, "r", encoding="utf-8") as f:
            try:
                data = yaml.safe_load(f)
            except yaml.YAMLError as exc:
                raise ValueError(f"YAML 解析失败 [{path}]: {exc}") from exc

        if data is None:
            return {}
        if not isinstance(data, dict):
            raise ValueError(f"YAML 根节点必须是键值对，当前类型: {type(data).__name__} [{path}]")
        return data

    @staticmethod
    def safe_dump(data: Dict[str, Any], file_path: str | Path) -> None:
        """安全写入 YAML 文件。

        Args:
            data: 要写入的数据。
            file_path: 输出文件路径。
        """
        path = Path(file_path)
        path.parent.mkdir(parents=True, exist_ok=True)

        with open(path, "w", encoding="utf-8") as f:
            yaml.safe_dump(data, f, allow_unicode=True, sort_keys=False)

    @staticmethod
    def deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
        """递归深合并两个字典。

        优先级: override 覆盖 base。
        Args:
            base: 基础配置。
            override: 高优先级覆盖配置。

        Returns:
            合并后的新字典。
        """
        result = dict(base)
        for key, value in override.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = YamlUtils.deep_merge(result[key], value)
            else:
                result[key] = value
        return result

    @staticmethod
    def resolve_env_placeholders(data: Dict[str, Any]) -> Dict[str, Any]:
        """递归解析配置中的 ${ENV_VAR} 占位符。

        示例: password: "${TEST_ADMIN_PASSWORD}" → 读取环境变量。
        未设置的变量保持原样避免误用。

        Args:
            data: 原始配置字典。

        Returns:
            解析后的配置字典。
        """
        result: Dict[str, Any] = {}
        for key, value in data.items():
            if isinstance(value, dict):
                result[key] = YamlUtils.resolve_env_placeholders(value)
            elif isinstance(value, str) and value.startswith("${") and value.endswith("}"):
                env_name = value[2:-1].strip()
                result[key] = os.getenv(env_name, value)
            else:
                result[key] = value
        return result