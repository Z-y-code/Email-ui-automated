# -*- coding: utf-8 -*-
"""路径常量与目录管理工具。"""
from pathlib import Path

# ========== 项目根目录 ==========
PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent

# ========== 常用目录 ==========
CONFIG_DIR: Path = PROJECT_ROOT / "config"
DATA_DIR: Path = PROJECT_ROOT / "data"
CORE_DIR: Path = PROJECT_ROOT / "core"
PAGES_DIR: Path = PROJECT_ROOT / "pages"
TESTS_DIR: Path = PROJECT_ROOT / "tests"
UTILS_DIR: Path = PROJECT_ROOT / "utils"
REPORTS_DIR: Path = PROJECT_ROOT / "reports"
SCREENSHOTS_DIR: Path = PROJECT_ROOT / "screenshots"
LOGS_DIR: Path = PROJECT_ROOT / "logs"
SCRIPTS_DIR: Path = PROJECT_ROOT / "scripts"
NOTIFICATION_DIR: Path = PROJECT_ROOT / "notification"


def ensure_dir(path: str | Path) -> Path:
    """确保目录存在，不存在则自动创建。

    Args:
        path: 目录路径。

    Returns:
        目录的 Path 对象。
    """
    dir_path = Path(path)
    dir_path.mkdir(parents=True, exist_ok=True)
    return dir_path


def get_report_dirs() -> tuple[Path, Path]:
    """创建并返回 Allure 结果/报告目录。

    Returns:
        (allure_results, allure_report) 目录 Path。
    """
    results = ensure_dir(REPORTS_DIR / "allure-results")
    report = ensure_dir(REPORTS_DIR / "allure-report")
    return results, report


def get_root() -> Path:
    """返回项目根目录。"""
    return PROJECT_ROOT