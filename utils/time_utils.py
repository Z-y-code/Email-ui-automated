# -*- coding: utf-8 -*-
"""时间格式化工具。"""
from datetime import datetime


def get_now_str(fmt: str = "%Y%m%d_%H%M%S") -> str:
    """获取当前时间格式化字符串，用于目录/文件名命名。

    Args:
        fmt: 时间格式，默认 20260803_112233。

    Returns:
        格式化时间字符串。
    """
    return datetime.now().strftime(fmt)


def get_datetime_str(fmt: str = "%Y-%m-%d %H:%M:%S") -> str:
    """获取可读的当前时间字符串，用于日志/通知消息。

    Args:
        fmt: 时间格式，默认 2026-08-03 11:22:33。

    Returns:
        格式化时间字符串。
    """
    return datetime.now().strftime(fmt)


def get_today_str(fmt: str = "%Y%m%d") -> str:
    """获取当天日期字符串，用于日志滚动命名。

    Args:
        fmt: 日期格式，默认 20260803。

    Returns:
        日期字符串。
    """
    return datetime.now().strftime(fmt)