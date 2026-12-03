# -*- coding: utf-8 -*-
"""全局日志系统：基于 loguru，按天滚动 + 保留策略。"""
import sys
from pathlib import Path

from loguru import logger

from utils.path_utils import LOGS_DIR


def setup_logger(log_dir: str | Path = LOGS_DIR, retention: int = 7) -> None:
    """初始化全局日志系统。

    特性：
    - 控制台输出（彩色）
    - 文件按天滚动（0点分割）
    - 保留最近 N 天日志
    - 异常自动附带堆栈

    Args:
        log_dir: 日志输出目录，默认项目 logs/。
        retention: 日志保留天数，默认 7 天。
    """
    log_path = Path(log_dir)
    log_path.mkdir(parents=True, exist_ok=True)

    # 移除默认 handler，避免重复输出
    logger.remove()

    # 控制台 handler（INFO 及以上）
    logger.add(
        sys.stderr,
        level="INFO",
        enqueue=True,
        colorize=True,
        format=(
            "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
            "<level>{message}</level>"
        ),
    )

    # 文件 handler：按天滚动，保留 N 天
    logger.add(
        log_path / "test_{time:YYYY-MM-DD}.log",
        level="DEBUG",
        rotation="00:00",      # 每天零点滚动
        retention=f"{retention} days",
        compression="zip",     # 滚动后压缩归档
        encoding="utf-8",
        enqueue=True,          # 线程安全（可与 xdist 并行）
        format=(
            "{time:YYYY-MM-DD HH:mm:ss.SSS} | "
            "{level: <8} | "
            "{name}:{function}:{line} - {message}"
        ),
    )


def get_logger():
    """返回全局 loguru logger 实例。"""
    return logger